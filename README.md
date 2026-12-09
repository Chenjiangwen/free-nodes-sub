# 免费节点订阅中心

实测时间：2026-12-09 17:27 CST｜测试方：用户本机 Clash Verge（中国本地实测，非服务器侧参考分）

## 订阅链接（Clash Meta 可直接导入，匿名访问无需登录）

- 全部实测可用节点（340 个）：[https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/all.yaml](https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/all.yaml)
- 实测最快 30 个（本机实测延迟最低）：[https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/fastest.yaml](https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/fastest.yaml)
- ChatGPT 实测可用（324 个）：[https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/chatgpt.yaml](https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/chatgpt.yaml)

## 数据说明

- 本次在用户本机（Mac，Clash Verge）实测全部 365 个节点：先用 gstatic generate_204 直连测速（超时 5 秒），340 个可用；再对可用节点实测 ChatGPT（chatgpt.com），324 个可用。延迟为中国本地实测。
- 延迟范围 86–1147 ms，中位数 274 ms，p90 348 ms。存活率：shadowsocks 171/181、vless 74/80、vmess 65/69、hysteria2 21/23、socks5 7/8、trojan 1/3、http 1/1。
- “实测最快 30 个”按本机实测 gstatic 延迟从低到高排；其中 3 个 ChatGPT 实测不通（hysteria2-1827145159、hysteria2-2063831135、🏳[www.v2nodes.com] ss- #10）。
- hysteria / hysteria2 的 up / down 为默认值（10 Mbps / 100 Mbps），不是实测带宽，仅为满足 Clash 配置格式要求。
- 本仓库为快照；节点会随时间失效，下次本机实测后会重新推送更新。

## 实测最快 30 个

| # | 节点名 | 协议 | 服务器 | 端口 | 实测延迟 | ChatGPT 实测 |
|---|--------|------|--------|------|----------|--------------|
| 1 | vless-2115999813 | vless | 23.175.24.78 | 443 | 86 ms | ✓ 可用 |
| 2 | vless-2128501575 | vless | 23.175.24.62 | 443 | 86 ms | ✓ 可用 |
| 3 | vless-2129329428 | vless | 116.206.93.33 | 443 | 87 ms | ✓ 可用 |
| 4 | SOCKS5 103.248.150.50 | socks5 | 103.248.150.50 | 42000 | 88 ms | ✓ 可用 |
| 5 | vless-2116347080 | vless | 103.137.215.121 | 443 | 88 ms | ✓ 可用 |
| 6 | vless-2125348505 | vless | 158.101.151.157 | 443 | 89 ms | ✓ 可用 |
| 7 | 🇯🇵JP-168.138.205.100-0242 | ss | 168.138.205.100 | 53758 | 89 ms | ✓ 可用 |
| 8 | SOCKS5 103.248.150.238 | socks5 | 103.248.150.238 | 42000 | 90 ms | ✓ 可用 |
| 9 | hysteria2-1827145159 | hysteria2 | 8.209.247.109 | 443 | 90 ms | ✗ 不通 |
| 10 | hysteria2-2063831135 | hysteria2 | 8.211.175.236 | 8443 | 92 ms | ✗ 不通 |
| 11 | 🏳[www.v2nodes.com] ss- #10 | ss | 47.245.40.193 | 5555 | 96 ms | ✗ 不通 |
| 12 | hysteria2-2076600409 | hysteria2 | 129.225.181.46 | 8443 | 97 ms | ✓ 可用 |
| 13 | 🇯🇵JP-84.247.155.196-0230 | ss | 84.247.155.196 | 443 | 118 ms | ✓ 可用 |
| 14 | hysteria2-1828371338 | hysteria2 | 103.115.109.49 | 443 | 119 ms | ✓ 可用 |
| 15 | hysteria2-1832765364 | hysteria2 | 160.187.100.109 | 443 | 120 ms | ✓ 可用 |
| 16 | vless-2078101884 | vless | 46.250.250.149 | 2053 | 137 ms | ✓ 可用 |
| 17 | HTTP twmoon1-cdn-route.couldflare-cdn.com | http | twmoon1-cdn-route.couldflare-cdn.com | 1443 | 141 ms | ✓ 可用 |
| 18 | hysteria2-1853488242 | hysteria2 | 132.226.226.189 | 50160 | 148 ms | ✓ 可用 |
| 19 | shadowsocks-2113105133 | ss | 3.36.122.11 | 443 | 150 ms | ✓ 可用 |
| 20 | vless-2109930787 | vless | 149.88.106.72 | 52014 | 150 ms | ✓ 可用 |
| 21 | vless-2122755745 | vless | 151.245.106.49 | 2053 | 151 ms | ✓ 可用 |
| 22 | vmess-1863422780 | vmess | 149.88.23.202 | 18000 | 151 ms | ✓ 可用 |
| 23 | hysteria2-2063831133 | hysteria2 | 152.70.237.123 | 2053 | 152 ms | ✓ 可用 |
| 24 | vmess-1827161063 | vmess | 149.88.23.207 | 18000 | 152 ms | ✓ 可用 |
| 25 | 🇸🇬[www.v2nodes.com] ss-SG-1615... #2 | ss | 149.88.107.47 | 19999 | 152 ms | ✓ 可用 |
| 26 | 🇸🇬[www.v2nodes.com] ss-SG-1615... #1 | ss | 149.88.107.74 | 19999 | 153 ms | ✓ 可用 |
| 27 | shadowsocks-1828227303 | ss | 68.183.227.45 | 8080 | 154 ms | ✓ 可用 |
| 28 | vless-2127156349 | vless | 66.90.116.78 | 443 | 154 ms | ✓ 可用 |
| 29 | shadowsocks-1870576255 | ss | 128.1.186.73 | 8080 | 155 ms | ✓ 可用 |
| 30 | shadowsocks-1870576189 | ss | 68.183.235.240 | 8080 | 156 ms | ✓ 可用 |

完整 340 个节点见 [index.html](https://chenjiangwen.github.io/free-nodes-sub/)（GitHub Pages）或仓库内的 index.html。
