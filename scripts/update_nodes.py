#!/usr/bin/env python3
"""Free node pipeline: fetch public sources, dedupe, TCP-probe all candidates,
measure real latency with Mihomo url-test, and publish only working nodes.

Outputs (in repo root): all.yaml, fastest.yaml, chatgpt.yaml, index.html,
README.md, stats.json.

Honesty notes (also written into README/index.html):
- hysteria/hysteria2 up/down defaults (10/100 Mbps) are placeholders so Clash
  accepts the config, NOT measured bandwidth.
- chatgpt.yaml membership is inferred from the node country (name/flag), NOT
  a live ChatGPT unlock test.
- A node is "working" only if its TCP port answers AND Mihomo url-test
  returns a delay to https://www.gstatic.com/generate_204. If Mihomo
  measures 0 working nodes, the script exits non-zero and publishes
  nothing (a TCP-only list would be dishonest: a listening port does not
  mean the proxy works, and Cloudflare-fronted hosts answer TCP without
  proxying).
"""
import asyncio
import base64
import copy
import html as htmlmod
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import yaml
from concurrent.futures import ThreadPoolExecutor

REPO_RAW_BASE = "https://raw.githubusercontent.com/Chenjiangwen/free-nodes-sub/main"
TEST_URL = "https://www.gstatic.com/generate_204"

# Kill-switch (added 2026-12-09): the user reverted to the Muse Space-tested
# files and does not want GitHub Actions to overwrite them. When DISABLED is
# True the workflow run exits 0 immediately without fetching, testing or
# publishing anything. To re-enable, set DISABLED = False below (or set the
# env var UPDATE_NODES_DISABLED=0) and push.
DISABLED = os.environ.get("UPDATE_NODES_DISABLED", "1") != "0"
MIHOMO_BIN = os.environ.get("MIHOMO_BIN", "./mihomo")
TCP_TIMEOUT = float(os.environ.get("TCP_TIMEOUT", "3"))
TCP_CONCURRENCY = int(os.environ.get("TCP_CONCURRENCY", "100"))
MAX_MIHOMO = int(os.environ.get("MAX_MIHOMO", "2000"))
MAX_TOTAL_PARSED = int(os.environ.get("MAX_TOTAL_PARSED", "0"))  # 0 = no cap

SOURCES = [
    ("Pawdroid 免费节点", "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub"),
    ("ermaozi 订阅聚合", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/v2ray.txt"),
    ("freefq 免费节点", "https://raw.githubusercontent.com/freefq/free/master/v2"),
    ("ripaojiedian 免费节点", "https://raw.githubusercontent.com/ripaojiedian/freenode/main/sub"),
    ("V2RayAggregator 聚合", "https://raw.githubusercontent.com/mahdibland/V2RayAggregator/master/sub/sub_merge.txt"),
    ("ermaozi Clash 配置", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/clash.yml"),
    ("AutoMergePublicNodes", "https://raw.githubusercontent.com/chengaopan/AutoMergePublicNodes/master/list.txt"),
    ("morpheusadam best 2000", "https://raw.githubusercontent.com/morpheusadam/v2ray-config/main/subs/bundles/best.txt"),
    ("Au1rxx free-vpn clash", "https://raw.githubusercontent.com/Au1rxx/free-vpn-subscriptions/main/output/clash.yaml"),
    ("OpenRay 有效节点", "https://raw.githubusercontent.com/sakha1370/OpenRay/refs/heads/main/output/all_valid_proxies.txt"),
    ("roosterkid openproxylist", "https://raw.githubusercontent.com/roosterkid/openproxylist/main/V2RAY_RAW.txt"),
    ("Barabama FreeNodes merged", "https://raw.githubusercontent.com/Barabama/FreeNodes/master/nodes/merged.txt"),
]

FLAG_TO_CC = {
    "🇺🇸": "US", "🇯🇵": "JP", "🇭🇰": "HK", "🇸🇬": "SG", "🇹🇼": "TW",
    "🇰🇷": "KR", "🇬🇧": "GB", "🇩🇪": "DE", "🇫🇷": "FR", "🇳🇱": "NL",
    "🇨🇦": "CA", "🇦🇺": "AU", "🇳🇿": "NZ", "🇮🇪": "IE", "🇨🇭": "CH",
    "🇸🇪": "SE", "🇳🇴": "NO", "🇩🇰": "DK", "🇫🇮": "FI", "🇵🇱": "PL",
    "🇮🇹": "IT", "🇪🇸": "ES", "🇵🇹": "PT", "🇲🇽": "MX", "🇧🇷": "BR",
    "🇮🇳": "IN", "🇮🇩": "ID", "🇹🇭": "TH", "🇻🇳": "VN", "🇲🇾": "MY",
    "🇵🇭": "PH", "🇦🇪": "AE", "🇮🇱": "IL", "🇹🇷": "TR", "🇿🇦": "ZA",
    "🇷🇺": "RU", "🇨🇳": "CN", "🇺🇦": "UA", "🇦🇹": "AT", "🇧🇪": "BE",
    "🇨🇿": "CZ", "🇬🇷": "GR", "🇭🇺": "HU", "🇷🇴": "RO", "🇱🇹": "LT",
    "🇱🇻": "LV", "🇪🇪": "EE", "🇮🇸": "IS", "🇱🇺": "LU", "🇦🇷": "AR",
    "🇨🇱": "CL", "🇨🇴": "CO", "🇵🇪": "PE", "🇪🇬": "EG", "🇳🇬": "NG",
    "🇰🇪": "KE", "🇵🇰": "PK", "🇧🇩": "BD", "🇳🇵": "NP", "🇱🇰": "LK",
    "🇰🇿": "KZ", "🇺🇿": "UZ", "🇬🇪": "GE", "🇦🇲": "AM", "🇦🇿": "AZ",
    "🇧🇭": "BH", "🇶🇦": "QA", "🇰🇼": "KW", "🇴🇲": "OM", "🇸🇦": "SA",
    "🇯🇴": "JO", "🇱🇧": "LB",
}
CN_NAME_TO_CC = {
    "美国": "US", "日本": "JP", "香港": "HK", "新加坡": "SG", "台湾": "TW",
    "韩国": "KR", "英国": "GB", "德国": "DE", "法国": "FR", "荷兰": "NL",
    "加拿大": "CA", "澳大利亚": "AU", "澳洲": "AU", "新西兰": "NZ",
    "爱尔兰": "IE", "瑞士": "CH", "瑞典": "SE", "挪威": "NO", "丹麦": "DK",
    "芬兰": "FI", "波兰": "PL", "意大利": "IT", "西班牙": "ES",
    "葡萄牙": "PT", "墨西哥": "MX", "巴西": "BR", "印度": "IN",
    "印尼": "ID", "泰国": "TH", "越南": "VN", "马来西亚": "MY",
    "菲律宾": "PH", "阿联酋": "AE", "以色列": "IL", "土耳其": "TR",
    "南非": "ZA", "俄罗斯": "RU", "中国": "CN", "乌克兰": "UA",
    "奥地利": "AT", "比利时": "BE", "捷克": "CZ", "希腊": "GR",
    "匈牙利": "HU", "罗马尼亚": "RO", "立陶宛": "LT", "拉脱维亚": "LV",
    "爱沙尼亚": "EE", "冰岛": "IS", "阿根廷": "AR", "智利": "CL",
    "哥伦比亚": "CO", "秘鲁": "PE", "埃及": "EG", "尼日利亚": "NG",
    "肯尼亚": "KE", "巴基斯坦": "PK", "哈萨克斯坦": "KZ",
}
CC_CODES = sorted(set(list(FLAG_TO_CC.values()) + list(CN_NAME_TO_CC.values())))
CC_RE = re.compile(r"(?<![A-Za-z])(US|JP|HK|SG|TW|KR|GB|UK|DE|FR|NL|CA|AU|NZ|IE|CH|SE|NO|DK|FI|PL|IT|ES|PT|MX|BR|IN|ID|TH|VN|MY|PH|AE|IL|TR|ZA|RU|CN|UA|AT|BE|CZ|GR|HU|RO|LT|LV|EE|IS|LU|AR|CL|CO|PE|EG|NG|KE|PK|BD|NP|LK|KZ|UZ|GE|AM|AZ|BH|QA|KW|OM|SA|JO|LB)(?![A-Za-z])")
CHATGPT_BLOCKED_CC = {"CN", "RU", "IR", "KP", "CU", "SY"}


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}Z] {msg}", flush=True)


def infer_country(name):
    if not name:
        return None
    for flag, cc in FLAG_TO_CC.items():
        if flag in name:
            return cc
    for cn, cc in CN_NAME_TO_CC.items():
        if cn in name:
            return cc
    m = CC_RE.search(name.upper())
    if m:
        cc = m.group(1)
        return "GB" if cc == "UK" else cc
    return None


def b64decode_loose(s):
    s = re.sub(r"\s+", "", s.strip())
    s += "=" * (-len(s) % 4)
    try:
        return base64.urlsafe_b64decode(s).decode("utf-8", errors="replace")
    except Exception:
        try:
            return base64.b64decode(s).decode("utf-8", errors="replace")
        except Exception:
            return None


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 free-nodes-bot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def extract_uri_lines(text):
    """Return a list of proxy URI lines from raw source content."""
    lines = []
    t = text.strip()
    if not t:
        return lines
    # Clash YAML?
    if re.search(r"(?m)^proxies\s*:", t):
        try:
            d = yaml.safe_load(t)
            if isinstance(d, dict) and isinstance(d.get("proxies"), list):
                return [("yaml", p) for p in d["proxies"]]
        except Exception:
            pass
    # Whole-file base64?
    if "://" not in t[:2000] and len(t) > 100 and re.fullmatch(r"[A-Za-z0-9+/=\r\n]+", t):
        dec = b64decode_loose(t)
        if dec and "://" in dec:
            t = dec
    for raw in t.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "://" in line:
            lines.append(("uri", line))
        elif len(line) > 100 and re.fullmatch(r"[A-Za-z0-9+/=]+", line):
            dec = b64decode_loose(line)
            if dec:
                for sub in dec.splitlines():
                    sub = sub.strip()
                    if "://" in sub:
                        lines.append(("uri", sub))
    return lines


# ---------------- URI parsing ----------------

def _q(url):
    return {k: v[0] for k, v in urllib.parse.parse_qs(url.query).items()}


def _name(url, default):
    frag = urllib.parse.unquote(url.fragment or "")
    return frag.strip() or default


def _hostport(netloc):
    if "@" in netloc:
        netloc = netloc.rsplit("@", 1)[1]
    if netloc.startswith("["):
        host, _, rest = netloc[1:].partition("]:")
        port = rest or "0"
    elif ":" in netloc:
        host, _, port = netloc.rpartition(":")
    else:
        host, port = netloc, "0"
    try:
        port = int(port)
    except ValueError:
        port = 0
    return host.strip(), port


def parse_vmess(line):
    try:
        raw = line[len("vmess://"):]
        data = json.loads(b64decode_loose(raw))
    except Exception:
        return None
    server = (data.get("add") or "").strip()
    try:
        port = int(data.get("port") or 0)
    except ValueError:
        port = 0
    if not server or not port:
        return None
    node = {
        "name": (data.get("ps") or f"vmess-{server}:{port}").strip(),
        "type": "vmess", "server": server, "port": port,
        "uuid": str(data.get("id") or ""),
        "alterId": int(data.get("aid") or 0),
        "cipher": (data.get("scy") or "auto"),
    }
    net = (data.get("net") or "tcp").lower()
    node["network"] = net
    if str(data.get("tls") or "").lower() in ("tls", "1", "true"):
        node["tls"] = True
        if data.get("sni"):
            node["servername"] = str(data.get("sni"))
    if data.get("alpn"):
        node["alpn"] = [a.strip() for a in str(data.get("alpn")).split(",") if a.strip()]
    if net == "ws":
        node["ws-opts"] = {"path": data.get("path") or "/", "headers": {"Host": data.get("host") or server}}
    elif net == "grpc":
        node["grpc-opts"] = {"grpc-service-name": data.get("path") or ""}
    return node


def parse_vless_trojan(line, proto):
    try:
        url = urllib.parse.urlparse(line)
    except Exception:
        return None
    server, port = _hostport(url.netloc)
    if not server or not port:
        return None
    cred = urllib.parse.unquote(url.username or "")
    params = _q(url)
    tls_on = (params.get("security") or "").lower() in ("tls", "reality")
    node = {
        "name": _name(url, f"{proto}-{server}:{port}"),
        "type": proto, "server": server, "port": port,
    }
    if proto == "vless":
        node["uuid"] = cred
        if params.get("flow"):
            node["flow"] = params["flow"]
    else:
        node["password"] = cred
    if tls_on:
        node["tls"] = True
    if params.get("sni"):
        node["servername"] = params["sni"]
    if params.get("fp"):
        node["client-fingerprint"] = params["fp"]
    if params.get("alpn"):
        node["alpn"] = [a.strip() for a in params["alpn"].split(",") if a.strip()]
    net = (params.get("type") or "tcp").lower()
    node["network"] = net
    if net == "ws":
        node["ws-opts"] = {"path": params.get("path") or "/", "headers": {"Host": params.get("host") or server}}
    elif net == "grpc":
        node["grpc-opts"] = {"grpc-service-name": params.get("serviceName") or ""}
    if (params.get("security") or "").lower() == "reality":
        node["reality-opts"] = {"public-key": params.get("pbk", ""), "short-id": params.get("sid", "")}
    return node


def parse_ss(line):
    try:
        url = urllib.parse.urlparse(line)
    except Exception:
        return None
    name = _name(url, "")
    body = line[len("ss://"):].split("#", 1)[0]
    if "@" not in body:
        dec = b64decode_loose(body)
        if not dec or "@" not in dec:
            return None
        body = dec
    userinfo, _, hostport = body.rpartition("@")
    if ":" not in userinfo:
        dec = b64decode_loose(userinfo)
        if dec and ":" in dec:
            userinfo = dec
        else:
            return None
    method, _, password = userinfo.partition(":")
    method = urllib.parse.unquote(method)
    password = urllib.parse.unquote(password)
    if "?" in hostport:
        hostport = hostport.split("?", 1)[0]
    if ":" in hostport:
        server, _, port_s = hostport.rpartition(":")
    else:
        return None
    try:
        port = int(port_s)
    except ValueError:
        return None
    server = server.strip("[]")
    if not server or not port or not method:
        return None
    return {"name": name or f"ss-{server}:{port}", "type": "ss",
            "server": server, "port": port, "cipher": method, "password": password}


def parse_hysteria2(line):
    try:
        url = urllib.parse.urlparse(line)
    except Exception:
        return None
    server, port = _hostport(url.netloc)
    if not server or not port:
        return None
    params = _q(url)
    node = {"name": _name(url, f"hysteria2-{server}:{port}"), "type": "hysteria2",
            "server": server, "port": port,
            "password": urllib.parse.unquote(url.username or "")}
    if params.get("sni"):
        node["sni"] = params["sni"]
    if params.get("alpn"):
        node["alpn"] = [a.strip() for a in params["alpn"].split(",") if a.strip()]
    if params.get("obfs"):
        node["obfs"] = params["obfs"]
        if params.get("obfs-password"):
            node["obfs-password"] = params["obfs-password"]
    if params.get("insecure") == "1":
        node["skip-cert-verify"] = True
    return node


def parse_hysteria(line):
    try:
        url = urllib.parse.urlparse(line)
    except Exception:
        return None
    server, port = _hostport(url.netloc)
    if not server or not port:
        return None
    params = _q(url)
    auth = params.get("auth") or params.get("authstr") or params.get("authStr") or ""
    node = {"name": _name(url, f"hysteria-{server}:{port}"), "type": "hysteria",
            "server": server, "port": port}
    if auth:
        node["auth-str"] = auth
    if params.get("sni"):
        node["sni"] = params["sni"]
    if params.get("alpn"):
        node["alpn"] = [a.strip() for a in params["alpn"].split(",") if a.strip()]
    if params.get("insecure") == "1":
        node["skip-cert-verify"] = True
    node["protocol"] = params.get("protocol", "udp")
    return node


def parse_tuic(line):
    try:
        url = urllib.parse.urlparse(line)
    except Exception:
        return None
    server, port = _hostport(url.netloc)
    if not server or not port:
        return None
    params = _q(url)
    node = {"name": _name(url, f"tuic-{server}:{port}"), "type": "tuic",
            "server": server, "port": port,
            "uuid": urllib.parse.unquote(url.username or ""),
            "password": urllib.parse.unquote(url.password or "")}
    if params.get("sni"):
        node["sni"] = params["sni"]
    if params.get("alpn"):
        node["alpn"] = [a.strip() for a in params["alpn"].split(",") if a.strip()]
    if params.get("congestion_control"):
        node["congestion-controller"] = params["congestion_control"]
    if params.get("udp_relay_mode"):
        node["udp-relay-mode"] = params["udp_relay_mode"]
    return node


def parse_uri(line):
    low = line.lower()
    try:
        if low.startswith("vmess://"):
            return parse_vmess(line)
        if low.startswith("vless://"):
            return parse_vless_trojan(line, "vless")
        if low.startswith("trojan://"):
            return parse_vless_trojan(line, "trojan")
        if low.startswith("ss://"):
            return parse_ss(line)
        if low.startswith("hysteria2://") or low.startswith("hy2://"):
            return parse_hysteria2(line)
        if low.startswith("hysteria://"):
            return parse_hysteria(line)
        if low.startswith("tuic://"):
            return parse_tuic(line)
    except Exception:
        return None
    return None


# Clash allowlist per type (drop anything else so Mihomo -t never chokes)
ALLOW = {
    "vmess": ["name", "type", "server", "port", "uuid", "alterId", "cipher", "tls",
              "network", "ws-opts", "grpc-opts", "servername", "alpn", "client-fingerprint"],
    "vless": ["name", "type", "server", "port", "uuid", "flow", "tls", "network",
              "ws-opts", "grpc-opts", "servername", "alpn", "client-fingerprint", "reality-opts"],
    "trojan": ["name", "type", "server", "port", "password", "tls", "network",
               "ws-opts", "grpc-opts", "servername", "alpn", "client-fingerprint"],
    "ss": ["name", "type", "server", "port", "cipher", "password", "udp"],
    "hysteria2": ["name", "type", "server", "port", "password", "sni", "alpn",
                  "obfs", "obfs-password", "skip-cert-verify", "up", "down"],
    "hysteria": ["name", "type", "server", "port", "auth-str", "sni", "alpn",
                 "protocol", "skip-cert-verify", "up", "down"],
    "tuic": ["name", "type", "server", "port", "uuid", "password", "sni", "alpn",
             "congestion-controller", "udp-relay-mode", "skip-cert-verify"],
}


# Shadowsocks ciphers Mihomo v1.19.26 actually accepts (verified with
# `mihomo -t` on 2026-12-09). Anything else fails the WHOLE config
# validation: one node with an unknown cipher (garbage bytes from a
# malformed ss:// link, or "chacha20-poly1305" without "-ietf-") makes
# `mihomo -t` reject the file, and the old code only retried 5 drops.
SS_CIPHERS = {
    "aes-128-gcm", "aes-256-gcm", "chacha20-ietf-poly1305",
    "xchacha20-ietf-poly1305", "aes-128-ctr", "aes-256-ctr",
    "aes-128-cfb", "aes-256-cfb", "chacha20-ietf", "xchacha20",
    "rc4-md5", "none",
    "2022-blake3-aes-128-gcm", "2022-blake3-aes-256-gcm",
    "2022-blake3-chacha20-poly1305",
}
SS_CIPHER_ALIASES = {
    "chacha20-poly1305": "chacha20-ietf-poly1305",
    "xchacha20-poly1305": "xchacha20-ietf-poly1305",
}
# 2022-* ciphers need a base64 key of exactly this many bytes.
SS_2022_KEYLEN = {
    "2022-blake3-aes-128-gcm": 16,
    "2022-blake3-aes-256-gcm": 32,
    "2022-blake3-chacha20-poly1305": 32,
}


def _clean_ss(node):
    """Validate/normalize an ss node's cipher; return False to drop it."""
    cipher = str(node.get("cipher") or "").strip().lower()
    cipher = SS_CIPHER_ALIASES.get(cipher, cipher)
    password = str(node.get("password") or "")
    # Garbage bytes (from malformed base64 in the source) can never be a
    # real cipher/password; drop the node here instead of letting it fail
    # the whole Mihomo config validation later.
    if (not cipher or cipher not in SS_CIPHERS or not password
            or any(ord(c) < 0x20 or ord(c) == 0x7F for c in cipher + password)):
        return False
    node["cipher"] = cipher
    if cipher in SS_2022_KEYLEN:
        try:
            raw = base64.urlsafe_b64decode(password + "=" * (-len(password) % 4))
        except Exception:
            return False
        if len(raw) != SS_2022_KEYLEN[cipher]:
            return False
    return True


def sanitize(node):
    """Return a Clash-safe proxy dict, or None to drop."""
    if not isinstance(node, dict):
        return None
    t = node.get("type")
    if t not in ALLOW:
        return None
    server = str(node.get("server") or "").strip()
    try:
        port = int(node.get("port") or 0)
    except (TypeError, ValueError):
        return None
    if not server or not (1 <= port <= 65535):
        return None
    if t in ("vmess", "vless") and not node.get("uuid"):
        return None
    if t in ("trojan", "hysteria2") and not node.get("password"):
        return None
    if t == "ss" and (not node.get("cipher") or not node.get("password")):
        return None
    if t == "ss" and not _clean_ss(node):
        return None  # unknown/garbage cipher (or bad 2022-* key): unusable
    if t == "hysteria" and not node.get("auth-str"):
        return None  # unauthenticated hysteria v1 is unusable; drop it
    if t in ("hysteria", "hysteria2"):
        node.setdefault("up", "10 Mbps")    # default only, NOT measured bandwidth
        node.setdefault("down", "100 Mbps")  # default only, NOT measured bandwidth
    # Mihomo rejects unknown client fingerprints at runtime ("wrong
    # clientFingerprint:unsafe"); keep only fingerprints Mihomo knows.
    if node.get("client-fingerprint") not in (
            None, "chrome", "firefox", "safari", "ios", "android",
            "edge", "360", "qq", "random"):
        node.pop("client-fingerprint", None)
    if t == "vless" and isinstance(node.get("reality-opts"), dict):
        ro = node["reality-opts"]
        pbk = str(ro.get("public-key") or "")
        ok_key = False
        try:
            raw = base64.urlsafe_b64decode(pbk + "=" * (-len(pbk) % 4))
            ok_key = len(raw) == 32
        except Exception:
            ok_key = False
        if not ok_key:
            # No valid REALITY key: drop reality opts so Mihomo -t won't fail
            # the whole run; the node will then fail url-test honestly.
            node.pop("reality-opts", None)
        else:
            sid = str(ro.get("short-id") or "")
            # Mihomo rejects short-ids that are not exactly 16 hex chars
            # (verified: '58e8' and '0' fail validation, '' and 16 hex pass).
            if sid and not re.fullmatch(r"[0-9a-fA-F]{16}", sid):
                ro.pop("short-id", None)
    out = {}
    for k in ALLOW[t]:
        if k in node and node[k] not in (None, "", []):
            out[k] = node[k]
    out["server"] = server
    out["port"] = port
    out["name"] = (str(node.get("name") or f"{t}-{server}:{port}").strip()
                   or f"{t}-{server}:{port}")
    if t == "ss":
        out.setdefault("udp", True)
    return out


def cred_of(node):
    t = node["type"]
    if t in ("vmess", "vless"):
        return node.get("uuid", "")
    if t in ("trojan", "hysteria2"):
        return node.get("password", "")
    if t == "ss":
        return f"{node.get('cipher','')}:{node.get('password','')}"
    if t == "hysteria":
        return node.get("auth-str", "")
    if t == "tuic":
        return f"{node.get('uuid','')}:{node.get('password','')}"
    return ""


# ---------------- testing ----------------

async def _tcp_one(node, sem):
    async with sem:
        t0 = time.monotonic()
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(node["server"], node["port"]), timeout=TCP_TIMEOUT)
            ms = (time.monotonic() - t0) * 1000
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            return node, round(ms, 1)
        except Exception:
            return node, None


async def tcp_probe(nodes):
    sem = asyncio.Semaphore(TCP_CONCURRENCY)
    results = await asyncio.gather(*[_tcp_one(n, sem) for n in nodes])
    alive = [(n, ms) for n, ms in results if ms is not None]
    alive.sort(key=lambda x: x[1])
    return alive


def _delay_via_api(name, url, timeout_ms=5000):
    """GET /proxies/{name}/delay — returns delay ms, or None on failure.

    Verified 2026-12-09 against Mihomo v1.19.26: a working proxy returns
    {"delay": 75}, a dead one returns {"message": "An error occurred in
    the delay test"} (HTTP 500)."""
    qname = urllib.parse.quote(name, safe="")
    qurl = urllib.parse.quote(url, safe="")
    api = (f"http://127.0.0.1:9090/proxies/{qname}/delay"
           f"?timeout={timeout_ms}&url={qurl}")
    try:
        # NOTE: Mihomo (Meta) uses GET for the delay endpoint (older Clash
        # used PUT, which now returns HTTP 405 "Method Not Allowed").
        req = urllib.request.Request(api, method="GET",
                                     headers={"User-Agent": "nodes-bot"})
        with urllib.request.urlopen(req, timeout=timeout_ms / 1000 + 10) as r:
            data = json.loads(r.read().decode("utf-8"))
        d = data.get("delay")
        if isinstance(d, int) and d > 0:
            return d
        return None
    except Exception:
        return None


def mihomo_test(alive, workdir):
    """Measure real proxy latency with Mihomo's per-proxy delay API.

    Returns ({name: delay_ms}, name_to_node).

    Root cause of the 0/2000 failure in run #2 (verified 2026-12-09 with
    Mihomo v1.19.26, from source code + a live experiment with a
    known-good proxy):
    - The old code put all proxies in one url-test group and polled the
      group's member history for up to 300 s, assuming periodic re-tests.
    - Mihomo url-test groups default to lazy=true (parser.go:
      `groupOption := GroupCommonOption{Lazy: true}`), so the group tests
      exactly ONCE at startup; every later 30 s tick is skipped
      ("Skip once health check because we are lazy", seen in debug log).
    - The single startup round runs before Mihomo is ready and fails every
      proxy instantly (delay 65535 -> history 0), including a known-good
      proxy that scored 75 ms via the delay API 3 s later.
    - On top of that the health-check concurrency is capped at 10
      (healthcheck.go: b.SetLimit(10)), so a 2000-proxy round would take
      ~1000 s anyway, far beyond the 300 s poll deadline.
    Fix: do not rely on the group health check at all. Call the per-proxy
    delay API directly (verified working), in parallel, after waiting for
    Mihomo's API to answer. A failed test returns an error, never a
    fake delay, so a 0 result after this fix would mean the proxies
    really are all dead (or the runner cannot reach the test URL).
    """
    capped = alive[:MAX_MIHOMO]
    truncated = len(alive) - len(capped)
    if truncated > 0:
        log(f"Mihomo test capped at {MAX_MIHOMO} fastest-TCP nodes; {truncated} slower TCP-alive nodes skipped")
    names = []
    seen = set()
    proxies = []
    name_to_node = {}
    for n, _ms in capped:
        nm = n["name"]
        base, i = nm, 2
        while nm in seen:
            nm = f"{base}-{i}"
            i += 1
        seen.add(nm)
        p = dict(n)
        p["name"] = nm
        proxies.append(p)
        names.append(nm)
        name_to_node[nm] = n
    # No proxy-groups: the delay API tests each proxy directly, so no
    # url-test group (and its lazy startup-only health check) is needed.
    cfg = {
        "mixed-port": 7890, "allow-lan": False, "mode": "rule", "log-level": "warning",
        "ipv6": False, "unified-delay": True, "tcp-concurrent": True,
        "external-controller": "127.0.0.1:9090",
        "dns": {"enable": True, "listen": "127.0.0.1:5335", "enhanced-mode": "fake-ip",
                "nameserver": ["8.8.8.8", "1.1.1.1"]},
        "proxies": proxies,
        "rules": ["MATCH,DIRECT"],
    }
    os.makedirs(workdir, exist_ok=True)
    cfg_path = os.path.join(workdir, "config.yaml")
    if not os.path.exists(MIHOMO_BIN):
        log(f"Mihomo binary not found at {MIHOMO_BIN}; skipping real-latency test")
        return {}, {}
    # Validate config; if one bad proxy fails the whole file, drop it and retry
    # (max 100 retries) so a single bad node can't kill the real-latency stage.
    for attempt in range(101):
        with open(cfg_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
        chk = subprocess.run([MIHOMO_BIN, "-t", "-f", cfg_path],
                             capture_output=True, text=True, timeout=120)
        if chk.returncode == 0:
            break
        err = (chk.stderr or chk.stdout or "")
        log(f"Mihomo config validation failed (attempt {attempt + 1}): {err[-300:]}")
        m = re.search(r"proxy (\d+):", err)
        if m and attempt < 100:
            bad_idx = int(m.group(1))
            if 0 <= bad_idx < len(cfg["proxies"]):
                bad = cfg["proxies"].pop(bad_idx)
                name_to_node.pop(bad.get("name"), None)
                log(f"dropping invalid proxy {bad_idx}: {bad.get('name')} ({bad.get('type')})")
                continue
        log("Mihomo config validation failed, skipping real-latency test")
        return {}, {}
    else:
        return {}, {}
    log_file = open(os.path.join(workdir, "mihomo.log"), "w", encoding="utf-8")
    proc = subprocess.Popen([MIHOMO_BIN, "-f", cfg_path, "-d", workdir],
                            stdout=log_file, stderr=subprocess.STDOUT)
    delays = {}
    try:
        # Wait for the REST API to answer before testing anything: the old
        # code's startup health-check round failed every proxy because it
        # ran before Mihomo was ready.
        ready = False
        for _ in range(30):
            time.sleep(1)
            try:
                req = urllib.request.Request("http://127.0.0.1:9090/version",
                                             headers={"User-Agent": "nodes-bot"})
                with urllib.request.urlopen(req, timeout=5) as r:
                    if r.status == 200:
                        ready = True
                        break
            except Exception:
                continue
        if not ready:
            log("Mihomo REST API never answered; skipping real-latency test")
            return {}, {}
        time.sleep(2)
        # Control check: can the runner itself reach the test URL directly?
        # If not, a 0 result would be a runner-egress problem, not dead nodes.
        try:
            req = urllib.request.Request(TEST_URL, headers={"User-Agent": "nodes-bot"})
            with urllib.request.urlopen(req, timeout=10) as r:
                log(f"control: runner reaches {TEST_URL} directly, HTTP {r.status}")
        except Exception as e:
            log(f"control: runner CANNOT reach {TEST_URL} directly: {e}")
        # Test every proxy via the delay API, in parallel.
        test_urls = [TEST_URL, "https://cp.cloudflare.com/generate_204"]
        for url_i, test_url in enumerate(test_urls):
            if delays:
                break
            if url_i > 0:
                log(f"first test URL gave 0 delays; retrying all with fallback {test_url}")
            done = [0]
            total = len(names)
            with ThreadPoolExecutor(max_workers=40) as ex:
                futs = {ex.submit(_delay_via_api, nm, test_url): nm for nm in names}
                for fut in futs:
                    nm = futs[fut]
                    try:
                        d = fut.result()
                    except Exception:
                        d = None
                    if d:
                        delays[nm] = int(d)
                    done[0] += 1
                    if done[0] % 250 == 0 or done[0] == total:
                        log(f"Mihomo delay-API progress ({test_url}): {done[0]}/{total} tested, {len(delays)} working")
            log(f"Mihomo delay-API pass {url_i + 1} ({test_url}): {len(delays)}/{total} working")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
        log_file.close()
    if not delays:
        try:
            with open(os.path.join(workdir, "mihomo.log"), encoding="utf-8", errors="replace") as f:
                tail = f.read()[-2000:]
            log("Mihomo log tail (for diagnosis):\n" + tail)
        except Exception:
            pass
    return delays, name_to_node


# ---------------- output generation ----------------

TEMPLATE = json.loads(r'''{
 "mixed-port": 7890,
 "allow-lan": false,
 "mode": "rule",
 "log-level": "info",
 "unified-delay": true,
 "tcp-concurrent": true,
 "find-process-mode": "strict",
 "ipv6": false,
 "dns": {
  "enable": true,
  "listen": "127.0.0.1:5335",
  "enhanced-mode": "fake-ip",
  "fake-ip-range": "198.18.0.1/16",
  "use-system-hosts": false,
  "default-nameserver": [
   "180.76.76.76",
   "182.254.118.118",
   "8.8.8.8",
   "180.184.2.2"
  ],
  "nameserver": [
   "180.76.76.76",
   "119.29.29.29",
   "180.184.1.1",
   "223.5.5.5",
   "8.8.8.8",
   "https://223.6.6.6/dns-query#h3=true",
   "https://dns.alidns.com/dns-query",
   "https://cloudflare-dns.com/dns-query",
   "https://doh.pub/dns-query"
  ],
  "fallback": [
   "https://dns.quad9.net/dns-query",
   "https://dns.alidns.com/dns-query",
   "https://doh.pub/dns-query",
   "https://public.dns.iij.jp/dns-query",
   "https://101.101.101.101/dns-query",
   "https://208.67.220.220/dns-query",
   "tls://8.8.4.4",
   "tls://1.0.0.1:853",
   "https://cloudflare-dns.com/dns-query",
   "https://dns.google/dns-query"
  ],
  "fallback-filter": {
   "geoip": true,
   "ipcidr": [
    "240.0.0.0/4",
    "0.0.0.0/32",
    "127.0.0.1/32"
   ],
   "domain": [
    "+.google.com",
    "+.facebook.com",
    "+.twitter.com",
    "+.youtube.com",
    "+.xn--ngstr-lra8j.com",
    "+.google.cn",
    "+.googleapis.cn",
    "+.googleapis.com",
    "+.gvt1.com"
   ]
  },
  "fake-ip-filter": [
   "*.lan",
   "stun.*.*.*",
   "stun.*.*",
   "time.windows.com",
   "time.nist.gov",
   "time.apple.com",
   "time.asia.apple.com",
   "*.ntp.org.cn",
   "*.openwrt.pool.ntp.org",
   "time1.cloud.tencent.com",
   "time.ustc.edu.cn",
   "pool.ntp.org",
   "ntp.ubuntu.com",
   "ntp.aliyun.com",
   "ntp1.aliyun.com",
   "ntp2.aliyun.com",
   "ntp3.aliyun.com",
   "ntp4.aliyun.com",
   "ntp5.aliyun.com",
   "ntp6.aliyun.com",
   "ntp7.aliyun.com",
   "time1.aliyun.com",
   "time2.aliyun.com",
   "time3.aliyun.com",
   "time4.aliyun.com",
   "time5.aliyun.com",
   "time6.aliyun.com",
   "time7.aliyun.com",
   "*.time.edu.cn",
   "time1.apple.com",
   "time2.apple.com",
   "time3.apple.com",
   "time4.apple.com",
   "time5.apple.com",
   "time6.apple.com",
   "time7.apple.com",
   "time1.google.com",
   "time2.google.com",
   "time3.google.com",
   "time4.google.com",
   "music.163.com",
   "*.music.163.com",
   "*.126.net",
   "musicapi.taihe.com",
   "music.taihe.com",
   "songsearch.kugou.com",
   "trackercdn.kugou.com",
   "*.kuwo.cn",
   "api-jooxtt.sanook.com",
   "api.joox.com",
   "joox.com",
   "y.qq.com",
   "*.y.qq.com",
   "streamoc.music.tc.qq.com",
   "mobileoc.music.tc.qq.com",
   "isure.stream.qqmusic.qq.com",
   "dl.stream.qqmusic.qq.com",
   "aqqmusic.tc.qq.com",
   "amobile.music.tc.qq.com",
   "*.xiami.com",
   "*.music.migu.cn",
   "music.migu.cn",
   "*.msftconnecttest.com",
   "*.msftncsi.com",
   "localhost.ptlogin2.qq.com",
   "*.*.*.srv.nintendo.net",
   "*.*.stun.playstation.net",
   "xbox.*.*.microsoft.com",
   "*.ipv6.microsoft.com",
   "*.*.xboxlive.com",
   "speedtest.cros.wr.pvp.net"
  ]
 },
 "profile": {
  "store-selected": true,
  "store-fake-ip": false
 },
 "sniffer": {
  "enable": true,
  "parse-pure-ip": true,
  "sniff": {
   "TLS": {
    "ports": [
     443,
     8443
    ]
   },
   "HTTP": {
    "ports": [
     80,
     "8080-8880"
    ],
    "override-destination": true
   },
   "QUIC": {
    "ports": [
     443,
     8443
    ]
   }
  }
 },
 "geodata-mode": true,
 "geo-auto-update": true,
 "geodata-loader": "standard",
 "geo-update-interval": 24,
 "geox-url": {
  "geoip": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geoip.dat",
  "geosite": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geosite.dat",
  "mmdb": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/country.mmdb",
  "asn": "https://github.com/xishang0128/geoip/releases/download/latest/GeoLite2-ASN.mmdb"
 },
 "rule-providers": {
  "category-ads-all": {
   "type": "http",
   "behavior": "domain",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geosite/category-ads-all.mrs",
   "path": "./ruleset/category-ads-all.mrs",
   "interval": 86400,
   "format": "mrs"
  },
  "private": {
   "type": "http",
   "behavior": "domain",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geosite/private.mrs",
   "path": "./ruleset/private.mrs",
   "interval": 86400,
   "format": "mrs"
  },
  "private-ip": {
   "type": "http",
   "behavior": "ipcidr",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geoip/private.mrs",
   "path": "./ruleset/private-ip.mrs",
   "interval": 86400,
   "format": "mrs"
  },
  "geolocation-cn": {
   "type": "http",
   "behavior": "domain",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geosite/geolocation-cn.mrs",
   "path": "./ruleset/geolocation-cn.mrs",
   "interval": 86400,
   "format": "mrs"
  },
  "cn-ip": {
   "type": "http",
   "behavior": "ipcidr",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geoip/cn.mrs",
   "path": "./ruleset/cn-ip.mrs",
   "interval": 86400,
   "format": "mrs"
  },
  "geolocation-!cn": {
   "type": "http",
   "behavior": "domain",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geosite/geolocation-!cn.mrs",
   "path": "./ruleset/geolocation-!cn.mrs",
   "interval": 86400,
   "format": "mrs"
  },
  "cn": {
   "type": "http",
   "behavior": "domain",
   "url": "https://github.com/MetaCubeX/meta-rules-dat/raw/refs/heads/meta/geo/geosite/cn.mrs",
   "path": "./ruleset/cn.mrs",
   "interval": 86400,
   "format": "mrs"
  }
 },
 "rules": [
  "RULE-SET,category-ads-all,🛑 广告拦截",
  "RULE-SET,private,🏠 私有网络",
  "RULE-SET,private-ip,🏠 私有网络,no-resolve",
  "RULE-SET,geolocation-cn,🔒 国内服务",
  "RULE-SET,cn-ip,🔒 国内服务,no-resolve",
  "RULE-SET,geolocation-!cn,🌍 非中国",
  "RULE-SET,cn,🔒 国内服务",
  "MATCH,🐟 漏网之鱼"
 ],
 "proxy-groups": [
  {
   "name": "🚀 节点选择",
   "type": "select",
   "proxies": "__PROXIES__"
  },
  {
   "name": "⚡ 自动选择",
   "type": "url-test",
   "url": "https://www.gstatic.com/generate_204",
   "interval": 300,
   "lazy": false,
   "proxies": "__PROXIES__"
  },
  {
   "name": "🛑 广告拦截",
   "type": "select",
   "proxies": "__PROXIES__"
  },
  {
   "name": "🏠 私有网络",
   "type": "select",
   "proxies": "__PROXIES__"
  },
  {
   "name": "🔒 国内服务",
   "type": "select",
   "proxies": "__PROXIES__"
  },
  {
   "name": "🌍 非中国",
   "type": "select",
   "proxies": "__PROXIES__"
  },
  {
   "name": "🐟 漏网之鱼",
   "type": "select",
   "proxies": "__PROXIES__"
  }
 ]
}''')


def build_yaml(proxies, title):
    doc = copy.deepcopy(TEMPLATE)
    doc["proxies"] = proxies
    names = [p["name"] for p in proxies]
    for g in doc["proxy-groups"]:
        if g["name"] == "🚀 节点选择":
            g["proxies"] = ["⚡ 自动选择", "DIRECT", "REJECT"] + names
        elif g["name"] == "⚡ 自动选择":
            g["proxies"] = list(names)
        elif g["name"] == "🛑 广告拦截":
            g["proxies"] = ["REJECT", "DIRECT", "🚀 节点选择"]
        else:
            prefix = {"🏠 私有网络": ["DIRECT", "REJECT", "🚀 节点选择"],
                      "🔒 国内服务": ["DIRECT", "REJECT", "🚀 节点选择"],
                      "🌍 非中国": ["🚀 节点选择", "⚡ 自动选择", "DIRECT", "REJECT"],
                      "🐟 漏网之鱼": ["🚀 节点选择", "⚡ 自动选择", "DIRECT", "REJECT"]}.get(g["name"], [])
            g["proxies"] = prefix + names
    header = f"# {title}\n# Generated by GitHub Actions (scripts/update_nodes.py); only nodes that passed TCP + Mihomo url-test are included.\n"
    return header + yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)


def build_html(rows, updated, stats):
    data_json = json.dumps(rows, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>免费节点列表 - 仅含实测可用节点</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;margin:0 auto;max-width:1100px;padding:16px;color:#222}}
h1{{font-size:20px}} .meta{{color:#666;font-size:13px;line-height:1.7}}
input,select{{padding:6px 8px;margin:4px 4px 12px 0;font-size:14px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}
th,td{{border:1px solid #ddd;padding:5px 8px;text-align:left}}
th{{background:#f4f4f4;cursor:pointer;position:sticky;top:0}}
tr:nth-child(even){{background:#fafafa}}
a{{color:#0969da}}
</style></head><body>
<h1>免费节点列表（仅含实测可用节点）</h1>
<p class="meta">更新时间：{htmlmod.escape(updated)}（UTC）· 候选 {stats['parsed_unique']} 个 · TCP 存活 {stats['tcp_alive']} 个 · Mihomo 实测可用 {stats['mihomo_alive']} 个<br>
订阅链接（Clash Meta 直接导入，匿名可拉取）：<br>
<a href="{REPO_RAW_BASE}/all.yaml">all.yaml（全部可用 {stats['all']} 个）</a> ·
<a href="{REPO_RAW_BASE}/fastest.yaml">fastest.yaml（最快 30 个）</a> ·
<a href="{REPO_RAW_BASE}/chatgpt.yaml">chatgpt.yaml（ChatGPT 地区推测可用 {stats['chatgpt']} 个）</a><br>
数据说明：每 4 小时由 GitHub Actions 从 {len(SOURCES)} 个公开免费来源抓取、去重；只有 TCP 端口能通且 Mihomo url-test 测出真实延迟的节点才会出现在这里；解锁为按国家/地区推测，不是实测解锁；hysteria/hysteria2 的 up/down 是默认值 10/100 Mbps（仅用于通过 Clash 校验），不是实测带宽；仅含公开免费节点，不含任何付费/私有订阅。</p>
<input id="q" placeholder="搜索节点名 / 服务器" style="width:260px">
<select id="proto"><option value="">全部协议</option></select>
<select id="cc"><option value="">全部国家/地区</option></select>
<table><thead><tr><th data-k="name">节点名</th><th data-k="type">协议</th><th data-k="country">国家/地区</th><th data-k="server">服务器</th><th data-k="port">端口</th><th data-k="delay">实测延迟(ms)</th><th data-k="chatgpt">ChatGPT推测</th><th data-k="source">来源</th></tr></thead><tbody id="tb"></tbody></table>
<p class="meta" id="count"></p>
<script>
const ROWS={data_json};
const protos=[...new Set(ROWS.map(r=>r.type))].sort();
const ccs=[...new Set(ROWS.map(r=>r.country))].sort();
const ps=document.getElementById('proto'), cs=document.getElementById('cc');
protos.forEach(p=>{{const o=document.createElement('option');o.value=p;o.textContent=p;ps.appendChild(o)}});
ccs.forEach(c=>{{const o=document.createElement('option');o.value=c;o.textContent=c;cs.appendChild(o)}});
let sortKey='delay', asc=true;
function render(){{
  const q=document.getElementById('q').value.toLowerCase();
  let list=ROWS.filter(r=>(!ps.value||r.type===ps.value)&&(!cs.value||r.country===cs.value)&&(!q||r.name.toLowerCase().includes(q)||r.server.toLowerCase().includes(q)));
  list=list.slice().sort((a,b)=>{{const x=a[sortKey],y=b[sortKey];return (x<y?-1:x>y?1:0)*(asc?1:-1)}});
  document.getElementById('tb').innerHTML=list.map(r=>`<tr><td>${{r.name}}</td><td>${{r.type}}</td><td>${{r.country}}</td><td>${{r.server}}</td><td>${{r.port}}</td><td>${{r.delay}}</td><td>${{r.chatgpt?'✅ 推测可用':'—'}}</td><td>${{r.source}}</td></tr>`).join('');
  document.getElementById('count').textContent='共 '+list.length+' 个节点（点击表头排序）';
}}
document.querySelectorAll('th').forEach(th=>th.onclick=()=>{{const k=th.dataset.k; if(sortKey===k) asc=!asc; else {{sortKey=k;asc=true}} render()}});
['q','proto','cc'].forEach(id=>document.getElementById(id).addEventListener('input',render));
render();
</script></body></html>
"""


def build_readme(rows, updated, stats, per_source):
    top = rows[:30]
    lines = []
    lines.append("# free-nodes-sub\n")
    lines.append("公开免费 Clash Meta 节点订阅 —— **只含实测可用节点**。\n")
    lines.append(f"更新时间：{updated}（UTC）· 由 GitHub Actions 每 4 小时自动抓取、检测、发布。\n")
    lines.append("## 订阅链接（Clash Meta 直接导入）\n")
    lines.append(f"- 全部可用节点（{stats['all']} 个）：`{REPO_RAW_BASE}/all.yaml`")
    lines.append(f"- 最快 30 个：`{REPO_RAW_BASE}/fastest.yaml`")
    lines.append(f"- ChatGPT 地区推测可用（{stats['chatgpt']} 个）：`{REPO_RAW_BASE}/chatgpt.yaml`\n")
    lines.append("节点页：https://chenjiangwen.github.io/free-nodes-sub/ （需在仓库 Settings > Pages 开启后访问）\n")
    lines.append("## 本次检测\n")
    lines.append(f"- 候选（去重后）：{stats['parsed_unique']} 个")
    lines.append(f"- TCP 端口存活：{stats['tcp_alive']} 个")
    lines.append(f"- Mihomo url-test 实测可用：{stats['mihomo_alive']} 个")
    lines.append(f"- 最终发布：全部 {stats['all']} / 最快 30 / ChatGPT {stats['chatgpt']}\n")
    lines.append("## 来源\n")
    lines.append("| 来源 | 拉到节点数 |")
    lines.append("|---|---|")
    for name, cnt in per_source:
        lines.append(f"| {name} | {cnt} |")
    lines.append("")
    lines.append("## 最快 30 个\n")
    lines.append("| # | 节点 | 协议 | 国家/地区 | 实测延迟(ms) | ChatGPT推测 |")
    lines.append("|---|---|---|---|---|---|")
    for i, r in enumerate(top, 1):
        lines.append(f"| {i} | {r['name']} | {r['type']} | {r['country']} | {r['delay']} | {'✅ 推测可用' if r['chatgpt'] else '—'} |")
    lines.append("")
    lines.append("## 说明\n")
    lines.append("- 只有 TCP 端口能通、且 Mihomo url-test（测 https://www.gstatic.com/generate_204）返回真实延迟的节点才会被发布；测不到的直接剔除。")
    lines.append("- ChatGPT 解锁为按国家/地区推测，不是实测解锁。")
    lines.append("- hysteria/hysteria2 的 up/down 是默认值 10/100 Mbps，仅用于通过 Clash 校验，不是实测带宽。")
    lines.append("- 仅含公开免费节点，不含任何付费/私有订阅。\n")
    return "\n".join(lines)


# ---------------- main ----------------

def main():
    if DISABLED:
        log("已停用（DISABLED=true）：跳过抓源、检测和发布，保留现有文件。")
        return
    t_start = time.time()
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    per_source = []
    all_nodes = []
    for name, url in SOURCES:
        try:
            text = fetch(url)
        except Exception as e:
            log(f"源失败 {name}: {e}")
            per_source.append((name, 0))
            continue
        items = extract_uri_lines(text)
        cnt = 0
        for kind, item in items:
            node = item if kind == "yaml" else parse_uri(item)
            if node is None:
                continue
            node["_source"] = name
            clean = sanitize(node)
            if clean:
                clean["_source"] = name
                all_nodes.append(clean)
                cnt += 1
        per_source.append((name, cnt))
        log(f"源 {name}: 解析出 {cnt} 个有效节点")
    log(f"解析总计 {len(all_nodes)} 个（含重复）")
    seen = set()
    uniq = []
    for n in all_nodes:
        key = (n["type"], n["server"].lower(), n["port"], cred_of(n))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(n)
    log(f"去重后 {len(uniq)} 个候选节点")
    if MAX_TOTAL_PARSED and len(uniq) > MAX_TOTAL_PARSED:
        uniq = uniq[:MAX_TOTAL_PARSED]
        log(f"本地测试上限：截取前 {MAX_TOTAL_PARSED} 个")

    alive = asyncio.run(tcp_probe(uniq))
    log(f"TCP 存活 {len(alive)} / {len(uniq)}")
    delays, name_to_node = mihomo_test(alive, "/tmp/mihomo-test")
    if not delays:
        log("ERROR: Mihomo url-test returned 0 working nodes. NOT publishing anything: "
            "a TCP-only list would be dishonest (a listening port does not mean the "
            "proxy works, and Cloudflare-fronted hosts answer TCP without proxying). "
            "Old files stay as-is; investigate the Actions log.")
        sys.exit(1)
    working = [(name_to_node[nm], d) for nm, d in delays.items() if nm in name_to_node]
    log(f"Mihomo 实测可用 {len(working)} 个")
    method = "mihomo"
    working.sort(key=lambda x: x[1])

    rows = []
    proxies = []
    seen_names = set()
    for n, delay in working:
        nm = n["name"]
        base, i = nm, 2
        while nm in seen_names:
            nm = f"{base}-{i}"
            i += 1
        seen_names.add(nm)
        cc = infer_country(nm) or "未知"
        chatgpt_ok = bool(cc and cc not in CHATGPT_BLOCKED_CC and cc != "未知")
        p = {k: v for k, v in n.items() if not k.startswith("_")}
        p["name"] = nm
        proxies.append(p)
        rows.append({"name": nm, "type": n["type"], "country": cc,
                     "server": n["server"], "port": n["port"], "delay": int(delay),
                     "chatgpt": chatgpt_ok, "source": n.get("_source", "")})
    chatgpt_proxies = [p for p, r in zip(proxies, rows) if r["chatgpt"]]
    fastest_proxies = proxies[:30]
    stats = {"parsed_unique": len(uniq), "tcp_alive": len(alive),
             "mihomo_alive": len(working), "method": method,
             "all": len(proxies), "fastest": len(fastest_proxies),
             "chatgpt": len(chatgpt_proxies),
             "updated_utc": updated, "duration_sec": round(time.time() - t_start, 1)}
    log(f"最终：全部 {stats['all']} / 最快 {stats['fastest']} / ChatGPT {stats['chatgpt']}（检测方式：{method}）")

    with open("all.yaml", "w", encoding="utf-8") as f:
        f.write(build_yaml(proxies, f"全部可用节点 {len(proxies)} 个（实测）"))
    with open("fastest.yaml", "w", encoding="utf-8") as f:
        f.write(build_yaml(fastest_proxies, f"实测最快 {len(fastest_proxies)} 个"))
    with open("chatgpt.yaml", "w", encoding="utf-8") as f:
        f.write(build_yaml(chatgpt_proxies, f"ChatGPT 地区推测可用 {len(chatgpt_proxies)} 个"))
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(build_html(rows, updated, stats))
    with open("README.md", "w", encoding="utf-8") as f:
        f.write(build_readme(rows, updated, stats, per_source))
    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump({"stats": stats, "per_source": per_source}, f, ensure_ascii=False, indent=2)
    log(f"完成，用时 {stats['duration_sec']} 秒")


if __name__ == "__main__":
    main()
