#include <linux/bpf.h>
#include <linux/if_ether.h>
#include <linux/ip.h>
#include <linux/tcp.h>
#include <linux/in.h>
#include <bpf/bpf_helpers.h>
#include <bpf/bpf_endian.h>

#define MAX_PING_THRESHOLD    2
#define MAX_CONNECT_THRESHOLD 3
#define MAX_SESSIONS_PER_IP   8
#define MQTT_PORT             1883
#define BLOCK_TTL_NS          (900ULL * 1000000000ULL)

struct tuple_key {
    __u32 src_ip;
    __u16 src_port;
    __u16 pad;
};

struct stats_info {
    __u32 connect_count;
    __u32 publish_count;
    __u32 ping_count;
    __u64 last_seen;
    __u8  counted_session;
};

struct block_info {
    __u64 block_ts_ns;
};

struct {
    __uint(type, BPF_MAP_TYPE_LRU_HASH);
    __uint(max_entries, 16384);
    __type(key, struct tuple_key);
    __type(value, struct stats_info);
} stateful_map SEC(".maps");

struct {
    __uint(type, BPF_MAP_TYPE_LRU_HASH);
    __uint(max_entries, 16384);
    __type(key, struct tuple_key);
    __type(value, struct block_info);
} blocked_tuples_map SEC(".maps");

struct {
    __uint(type, BPF_MAP_TYPE_LRU_HASH);
    __uint(max_entries, 4096);
    __type(key, __u32);
    __type(value, struct block_info);
} blocked_ips_map SEC(".maps");

struct {
    __uint(type, BPF_MAP_TYPE_LRU_HASH);
    __uint(max_entries, 4096);
    __type(key, __u32);
    __type(value, __u32);
} ip_sessions_map SEC(".maps");

SEC("xdp")
int xdp_stateful_filter(struct xdp_md *ctx) {
    void *data = (void *)(long)ctx->data;
    void *data_end = (void *)(long)ctx->data_end;

    struct ethhdr *eth = data;
    if ((void *)(eth + 1) > data_end) return XDP_PASS;
    if (eth->h_proto != bpf_htons(ETH_P_IP)) return XDP_PASS;

    struct iphdr *iph = (void *)(eth + 1);
    if ((void *)(iph + 1) > data_end) return XDP_PASS;
    if (iph->protocol != IPPROTO_TCP) return XDP_PASS;
    if (iph->ihl < 5) return XDP_PASS;

    __u32 ip_hdr_len = iph->ihl * 4;
    if ((void *)iph + ip_hdr_len > data_end) return XDP_PASS;

    struct tcphdr *tcph = (void *)iph + ip_hdr_len;
    if ((void *)(tcph + 1) > data_end) return XDP_PASS;
    if (bpf_ntohs(tcph->dest) != MQTT_PORT) return XDP_PASS;

    __u32 tcp_hdr_len = tcph->doff * 4;
    if (tcp_hdr_len < sizeof(struct tcphdr) || tcp_hdr_len > 60) return XDP_PASS;
    if ((void *)tcph + tcp_hdr_len > data_end) return XDP_PASS;

    __u32 src_ip = iph->saddr;
    struct tuple_key key = { .src_ip = src_ip, .src_port = tcph->source, .pad = 0 };
    __u64 now = bpf_ktime_get_ns();

    // Fast-Path 1: Bloqueio por IP (360s)
    struct block_info *blk_ip = bpf_map_lookup_elem(&blocked_ips_map, &src_ip);
    if (blk_ip) {
        if (now - blk_ip->block_ts_ns > BLOCK_TTL_NS) {
            bpf_map_delete_elem(&blocked_ips_map, &src_ip);
        } else {
            return XDP_DROP;
        }
    }

    // Fast-Path 2: Bloqueio por Tupla (360s)
    struct block_info *blk_tup = bpf_map_lookup_elem(&blocked_tuples_map, &key);
    if (blk_tup) {
        if (now - blk_tup->block_ts_ns > BLOCK_TTL_NS) {
            bpf_map_delete_elem(&blocked_tuples_map, &key);
        } else {
            return XDP_DROP;
        }
    }

    unsigned char *mqtt_payload = (unsigned char *)tcph + tcp_hdr_len;
    if ((void *)(mqtt_payload + 1) > data_end) return XDP_PASS;

    unsigned char mqtt_type = mqtt_payload[0] & 0xF0;
    struct stats_info *stats = bpf_map_lookup_elem(&stateful_map, &key);
    if (!stats) {
        struct stats_info new_stats = {0};
        new_stats.last_seen = now;
        bpf_map_update_elem(&stateful_map, &key, &new_stats, BPF_ANY);
        stats = bpf_map_lookup_elem(&stateful_map, &key);
        if (!stats) return XDP_PASS;
    }

    if (mqtt_type == 0x10) { // CONNECT
        stats->connect_count++;
        if (stats->connect_count > MAX_CONNECT_THRESHOLD && stats->publish_count == 0) {
            struct block_info nb = { .block_ts_ns = now };
            bpf_map_update_elem(&blocked_tuples_map, &key, &nb, BPF_ANY);
            bpf_map_update_elem(&blocked_ips_map, &src_ip, &nb, BPF_ANY);
            return XDP_DROP;
        }
        if (!stats->counted_session) {
            __u32 *cnt = bpf_map_lookup_elem(&ip_sessions_map, &src_ip);
            __u32 cur = cnt ? (*cnt + 1) : 1;
            bpf_map_update_elem(&ip_sessions_map, &src_ip, &cur, BPF_ANY);
            stats->counted_session = 1;
            if (cur > MAX_SESSIONS_PER_IP) {
                struct block_info nb = { .block_ts_ns = now };
                bpf_map_update_elem(&blocked_ips_map, &src_ip, &nb, BPF_ANY);
                return XDP_DROP;
            }
        }
    } else if (mqtt_type == 0x30) { // PUBLISH
        if (stats->counted_session) {
            __u32 *cnt = bpf_map_lookup_elem(&ip_sessions_map, &src_ip);
            if (cnt && *cnt > 0) {
                __u32 dec = *cnt - 1;
                bpf_map_update_elem(&ip_sessions_map, &src_ip, &dec, BPF_ANY);
            }
            stats->counted_session = 0;
        }
        stats->publish_count++;
    } else if (mqtt_type == 0xC0) { // PINGREQ (cego ao SUBSCRIBE)
        stats->ping_count++;
        if (stats->ping_count > MAX_PING_THRESHOLD && stats->publish_count == 0) {
            struct block_info nb = { .block_ts_ns = now };
            bpf_map_update_elem(&blocked_tuples_map, &key, &nb, BPF_ANY);
            bpf_map_update_elem(&blocked_ips_map, &src_ip, &nb, BPF_ANY);
            return XDP_DROP;
        }
    }

    stats->last_seen = now;
    return XDP_PASS;
}
char _license[] SEC("license") = "GPL";
