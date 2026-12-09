# 免费节点订阅中心

实测时间：2026-12-09 22:33 CST｜测试方：用户本机 Clash Verge（中国本地实测，非服务器侧参考分）

## 订阅链接（Clash Meta 可直接导入，匿名访问无需登录）

- 全部实测可用节点（22 个）：[https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/all.yaml](https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/all.yaml)
- 实测最快 30 个（本机实测延迟最低）：[https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/fastest.yaml](https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/fastest.yaml)
- ChatGPT 实测可用（17 个）：[https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/chatgpt.yaml](https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main/chatgpt.yaml)

## 数据说明

- 本次在用户本机（Mac，Clash Verge）实测全部 365 个节点：先用 gstatic generate_204 直连测速（超时 5 秒），22 个可用；再对可用节点实测 ChatGPT（chatgpt.com），17 个可用。延迟为中国本地实测。
- 延迟范围 117–1256 ms，中位数 221 ms，p90 1024 ms。存活率：shadowsocks 10/181、vless 5/80、vmess 1/69、hysteria2 0/23、socks5 5/8、trojan 0/3、http 1/1。
- “实测最快 30 个”按本机实测 gstatic 延迟从低到高排；其中 5 个 ChatGPT 实测不通（SOCKS5 66.80.2.252、SOCKS5 72.57.228.30、SOCKS5 23.230.200.136、🇳🇱 荷兰 | NLD、SOCKS5 202.155.99.212）。
- hysteria / hysteria2 的 up / down 为默认值（10 Mbps / 100 Mbps），不是实测带宽，仅为满足 Clash 配置格式要求。
- 本仓库为快照；节点会随时间失效，下次本机实测后会重新推送更新。

## 实测最快 30 个

| # | 节点名 | 协议 | 服务器 | 端口 | 实测延迟 | ChatGPT 实测 |
|---|--------|------|--------|------|----------|--------------|
| 1 | 🇸🇬 新加坡 | SGP | vless | 103.106.229.177 | 21002 | 117 ms | ✓ 可用 |
| 2 | vless-2044762725 | vless | 103.106.229.177 | 21001 | 118 ms | ✓ 可用 |
| 3 | vless-1951141189 | vless | 103.106.229.177 | 21003 | 121 ms | ✓ 可用 |
| 4 | vless-2014769565 | vless | 103.106.229.177 | 21004 | 121 ms | ✓ 可用 |
| 5 | 🇮🇹 意大利 | ITA #3 | ss | 202.50.253.81 | 19999 | 185 ms | ✓ 可用 |
| 6 | 新西兰+V2CROSS.COM | ss | 202.50.253.54 | 19999 | 187 ms | ✓ 可用 |
| 7 | 🏳[www.v2nodes.com] ss- #7 | ss | 202.50.253.72 | 19999 | 187 ms | ✓ 可用 |
| 8 | 🇮🇹 意大利 | ITA #7 | ss | 202.50.253.45 | 19999 | 188 ms | ✓ 可用 |
| 9 | 🇮🇹 意大利 | ITA #2 | ss | 202.50.253.36 | 19999 | 190 ms | ✓ 可用 |
| 10 | 🇮🇹 意大利 | ITA #1 | ss | 202.50.253.90 | 19999 | 191 ms | ✓ 可用 |
| 11 | SOCKS5 103.248.150.238 | socks5 | 103.248.150.238 | 42000 | 201 ms | ✓ 可用 |
| 12 | SOCKS5 66.80.2.252 | socks5 | 66.80.2.252 | 62000 | 242 ms | ✗ 不通 |
| 13 | SOCKS5 72.57.228.30 | socks5 | 72.57.228.30 | 62000 | 270 ms | ✗ 不通 |
| 14 | SOCKS5 23.230.200.136 | socks5 | 23.230.200.136 | 62000 | 347 ms | ✗ 不通 |
| 15 | 🇳🇱 荷兰 | NLD | vless | 31.77.131.6 | 443 | 380 ms | ✗ 不通 |
| 16 | 🏁RELAY-172.64.155.209-1820 | vmess | 172.64.155.209 | 8443 | 614 ms | ✓ 可用 |
| 17 | 新西兰+V2CROSS.COM #2 | ss | 202.50.253.18 | 19999 | 711 ms | ✓ 可用 |
| 18 | 🇮🇹 意大利 | ITA #4 | ss | 202.50.253.27 | 19999 | 729 ms | ✓ 可用 |
| 19 | SOCKS5 202.155.99.212 | socks5 | 202.155.99.212 | 62000 | 800 ms | ✗ 不通 |
| 20 | HTTP twmoon1-cdn-route.couldflare-cdn.com | http | twmoon1-cdn-route.couldflare-cdn.com | 1443 | 1024 ms | ✓ 可用 |
| 21 | 🇮🇹IT_4|3.5MB/s | ss | 202.50.253.99 | 19999 | 1248 ms | ✓ 可用 |
| 22 | 🇮🇹 意大利 | ITA #5 | ss | 202.50.253.63 | 19999 | 1256 ms | ✓ 可用 |

完整 22 个节点见 [index.html](https://chenjiangwen.github.io/free-nodes-sub/)（GitHub Pages）或仓库内的 index.html。
