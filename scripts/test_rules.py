import unittest
from urllib.parse import urlsplit

import yaml

from build import PRESETS, SYSTEMS, compile_rules, read, render


def domain_target(rules, host):
    for line in rules:
        kind, value, *tail = line.split(",")
        if kind == "DOMAIN-SUFFIX" and (host == value or host.endswith("." + value)):
            return tail[0]
    raise AssertionError(f"No explicit rule for {host}")


class Routing(unittest.TestCase):
    def test_directions(self):
        for preset in PRESETS:
            rules = read(f"presets/{preset}.yaml")["rules"]
            cn, other = ("DIRECT", "PROXY") if preset == "mainland" else ("PROXY", "DIRECT")
            for host in ("mp.weixin.qq.com", "www.bilibili.com", "music.163.com",
                         "www.taobao.com", "chat.deepseek.com", "pan.baidu.com"):
                self.assertEqual(domain_target(rules, host), cn)
            for host in ("github.com", "accounts.google.com", "chatgpt.com",
                         "claude.ai", "www.youtube.com", "www.netflix.com"):
                self.assertEqual(domain_target(rules, host), other)
            self.assertEqual(rules[-3:], [f"GEOSITE,cn,{cn}", f"GEOIP,CN,{cn}", f"MATCH,{other}"])
            self.assertEqual(sum(line.startswith("MATCH,") for line in rules), 1)
            self.assertFalse(any(line.startswith("PROCESS-") for line in rules))

    def test_private_first(self):
        for preset in PRESETS:
            rules = compile_rules(preset, apps="windows")
            self.assertEqual(domain_target(rules, "printer.local"), "DIRECT")
            for block in ("IP-CIDR,192.168.0.0/16", "IP-CIDR6,fc00::/7"):
                pos = rules.index(block + ",DIRECT,no-resolve")
                self.assertLess(pos, next(i for i, r in enumerate(rules) if r.startswith("PROCESS-")))

    def test_apps_and_custom_group(self):
        for system in SYSTEMS:
            for preset in PRESETS:
                rules = compile_rules(preset, "香港 01", system)
                self.assertEqual(yaml.safe_load(render(rules))["rules"], rules)
                self.assertTrue(any(line.startswith("PROCESS-NAME,") for line in rules))
                self.assertFalse(any(line.endswith(",PROXY") for line in rules))
        self.assertIn("PROCESS-NAME,Weixin.exe,回国", compile_rules("overseas", "回国", "windows"))

    def test_invalid_groups(self):
        for group in ("", "REJECT", "direct", "a,b", "a\nb"):
            with self.assertRaises(ValueError):
                compile_rules("mainland", group)

    def test_dns(self):
        for preset in PRESETS:
            dns = read(f"dns/{preset}.yaml")["dns"]
            cn = dns["nameserver-policy"]["geosite:cn"]
            self.assertEqual(dns["nameserver-policy"]["+.cn"], cn)
            self.assertTrue(dns["enable"] and dns["respect-rules"])
            self.assertEqual(dns["proxy-server-nameserver"],
                             cn if preset == "mainland" else dns["nameserver"])
            for uri in cn + dns["nameserver"]:
                url = urlsplit(uri)
                self.assertEqual((url.scheme, url.path), ("https", "/dns-query"))
                target = "DIRECT" if uri in dns["proxy-server-nameserver"] else "PROXY"
                self.assertEqual(domain_target(compile_rules(preset), url.hostname), target)
