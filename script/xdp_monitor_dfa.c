#include <linux/bpf.h>
#include <linux/if_ether.h>
#include <linux/in.h>
#include <linux/ip.h>
#include <linux/tcp.h>
#include <bpf/bpf_endian.h>
#include <bpf/bpf_helpers.h>

#define STATE_INIT           0
#define STATE_CONNECTED      1
#define STATE_SUBSCRIBED     2
#define STATE_ACTIVE_PUBLISH 3
#define STATE_BLOCKED        4

#define MQTT_MSG_CONNECT    0x10
#define MQTT_MSG_PUBLISH    0x30
#define MQTT_MSG_SUBSCRIBE  0x80
#define MQTT_MSG_PINGREQ    0xC0

#define MAX_PING_WITHOUT_DATA      2
#define MAX_RECONNECT_WITHOUT_DATA 3
#define MAX_IDLE_SESSIONS_PER_IP   8
#define BLOCK_TTL_NS (900ULL * 1000000000ULL)

struct tuple_key {
    __u32 src_ip;
    __u16 src_port;
    __u16 pad;
};

struct session_state {
    __u32 state;
    __u64 last_seen;
    __u32 ping_count;
    __u32 publish_count;
    __u32 connect_count;
    __u8  counted_idle;
};

struct block_info {
    __u64 block_ts_ns;
};

struct {
    __uint(type, BPF_MAP_TYPE_LRU_HASH);
    __uint(max_entries, 16384);
    __type(key, struct tuple_key);
    __type(value, struct session_state);
} dfa_session_map SEC(".maps");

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
} ip_idle_sessions_map SEC(".maps");

SEC("xdp")
int xdp_mqtt_dfa_filter(struct xdp_md *ctx) {
    void *data_end = (void *)(long)ctx->data_end;
    void *data = (void *)(long)ctx->data;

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
    if (tcph->dest != bpf_htons(1883)) return XDP_PASS;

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

    unsigned char *payload = (unsigned char *)tcph + tcp_hdr_len;
    if ((void *)(payload + 1) > data_end) return XDP_PASS;

    __u8 mqtt_msg_type = payload[0] & 0xF0;
    struct session_state *session = bpf_map_lookup_elem(&dfa_session_map, &key);

    if (!session) {
        struct session_state new_session = {};
        new_session.state = STATE_INIT;
        new_session.last_seen = now;
        bpf_map_update_elem(&dfa_session_map, &key, &new_session, BPF_ANY);
        session = bpf_map_lookup_elem(&dfa_session_map, &key);
        if (!session) return XDP_PASS;
    }

    switch (mqtt_msg_type) {
        case MQTT_MSG_CONNECT:
            session->connect_count++;
            if (session->state == STATE_CONNECTED &&
                session->connect_count > MAX_RECONNECT_WITHOUT_DATA &&
                session->publish_count == 0) {
                session->state = STATE_BLOCKED;
                struct block_info nb = { .block_ts_ns = now };
                bpf_map_update_elem(&blocked_tuples_map, &key, &nb, BPF_ANY);
                bpf_map_update_elem(&blocked_ips_map, &src_ip, &nb, BPF_ANY);
                return XDP_DROP;
            }
            if (!session->counted_idle) {
                __u32 *idle = bpf_map_lookup_elem(&ip_idle_sessions_map, &src_ip);
                __u32 cur_idle = idle ? (*idle + 1) : 1;
                bpf_map_update_elem(&ip_idle_sessions_map, &src_ip, &cur_idle, BPF_ANY);
                session->counted_idle = 1;
                if (cur_idle > MAX_IDLE_SESSIONS_PER_IP) {
                    session->state = STATE_BLOCKED;
                    struct block_info nb = { .block_ts_ns = now };
                    bpf_map_update_elem(&blocked_ips_map, &src_ip, &nb, BPF_ANY);
                    return XDP_DROP;
                }
            }
            session->state = STATE_CONNECTED;
            session->ping_count = 0;
            break;

        case MQTT_MSG_SUBSCRIBE:
            if (session->counted_idle) {
                __u32 *idle = bpf_map_lookup_elem(&ip_idle_sessions_map, &src_ip);
                if (idle && *idle > 0) {
                    __u32 dec = *idle - 1;
                    bpf_map_update_elem(&ip_idle_sessions_map, &src_ip, &dec, BPF_ANY);
                }
                session->counted_idle = 0;
            }
            if (session->state == STATE_CONNECTED || session->state == STATE_INIT) {
                session->state = STATE_SUBSCRIBED;
            }
            break;

        case MQTT_MSG_PUBLISH:
            if (session->counted_idle) {
                __u32 *idle = bpf_map_lookup_elem(&ip_idle_sessions_map, &src_ip);
                if (idle && *idle > 0) {
                    __u32 dec = *idle - 1;
                    bpf_map_update_elem(&ip_idle_sessions_map, &src_ip, &dec, BPF_ANY);
                }
                session->counted_idle = 0;
            }
            session->state = STATE_ACTIVE_PUBLISH;
            session->publish_count++;
            session->ping_count = 0;
            break;

        case MQTT_MSG_PINGREQ:
            if (session->state == STATE_CONNECTED) {
                session->ping_count++;
                if (session->ping_count > MAX_PING_WITHOUT_DATA) {
                    session->state = STATE_BLOCKED;
                    struct block_info nb = { .block_ts_ns = now };
                    bpf_map_update_elem(&blocked_tuples_map, &key, &nb, BPF_ANY);
                    bpf_map_update_elem(&blocked_ips_map, &src_ip, &nb, BPF_ANY);
                    return XDP_DROP;
                }
            }
            break;
    }

    session->last_seen = now;
    return XDP_PASS;
}

char _license[] SEC("license") = "GPL";
