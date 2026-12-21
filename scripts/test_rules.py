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

    def test_real_download_hosts_and_mirrors(self):
        # Exercise both the package index and hosts serving redirects, archives and blobs.
        sources = {
            "Git / releases": "github.com codeload.github.com raw.githubusercontent.com release-assets.githubusercontent.com objects.githubusercontent.com github-production-release-asset-2e65be.s3.amazonaws.com gitlab.com bitbucket.org",
            "Node / nvm / JS": "nodejs.org iojs.org registry.npmjs.org registry.yarnpkg.com get.pnpm.io jsr.io deno.land bun.sh cdn.jsdelivr.net unpkg.com",
            "Electron / web tests": "electronjs.org cdn.playwright.dev playwright.azureedge.net cdn.cypress.io storage.googleapis.com",
            "Python / uv / Conda": "pypi.org files.pythonhosted.org bootstrap.pypa.io www.python.org astral.sh install.python-poetry.org repo.anaconda.com conda.anaconda.org",
            "JVM / Android": "services.gradle.org downloads.gradle.org plugins.gradle.org plugins-artifacts.gradle.org repo.maven.apache.org repo1.maven.org oss.sonatype.org jitpack.io repo.scala-sbt.org repo.clojars.org dl.google.com maven.google.com api.adoptium.net",
            "Go / Rust": "go.dev dl.google.com proxy.golang.org sum.golang.org index.crates.io static.crates.io static.rust-lang.org sh.rustup.rs",
            "Native toolchains": "center2.conan.io vcpkg.io cmake.org releases.llvm.org ziglang.org download.qt.io repo.msys2.org",
            ".NET / Windows": "api.nuget.org globalcdn.nuget.org builds.dotnet.microsoft.com download.visualstudio.microsoft.com community.chocolatey.org www.powershellgallery.com",
            "Swift / Flutter": "cdn.cocoapods.org download.swift.org download.developer.apple.com pub.dev storage.googleapis.com download.flutter.io",
            "Ruby / PHP / Perl": "rubygems.org index.rubygems.org repo.packagist.org getcomposer.org cpan.metacpan.org",
            "Scientific": "cran.r-project.org cloud.r-project.org bioconductor.org pkg.julialang.org storage.julialang.net",
            "Functional / scripting": "hackage.haskell.org downloads.haskell.org stackage.org builds.hex.pm repo.hex.pm opam.ocaml.org luarocks.org code.dlang.org",
            "Containers / orchestration": "registry-1.docker.io auth.docker.io production.cloudflare.docker.com ghcr.io quay.io registry.k8s.io gcr.io us-docker.pkg.dev public.ecr.aws get.helm.sh registry.terraform.io",
            "System package managers": "deb.debian.org security.ubuntu.com dl-cdn.alpinelinux.org mirrors.fedoraproject.org download.opensuse.org geo.mirror.pkgbuild.com cache.nixos.org formulae.brew.sh dl.flathub.org",
            "Editors / plugins": "plugins.jetbrains.com download.jetbrains.com marketplace.visualstudio.com gallerycdn.vsassets.io open-vsx.org",
            "Models": "huggingface.co cas-bridge.xethub.hf.co transfer.xethub.hf.co cdn-lfs.hf.co download.pytorch.org registry.ollama.ai",
            "AI": "api.z.ai chat.z.ai zcode.z.ai api.openai.com api.anthropic.com generativelanguage.googleapis.com api.githubcopilot.com api.cursor.sh api.mistral.ai",
        }
        domestic = """www.douyin.com v3.douyinvod.com api.amemv.com api.snssdk.com
            api.douyinmusic.com open.bigmodel.cn chatglm.cn api.deepseek.com api.moonshot.cn
            dashscope.aliyuncs.com www.doubao.com www.modelscope.cn api.siliconflow.cn
            registry.npmmirror.com maven.aliyun.com mirrors.huaweicloud.com
            mirrors.tuna.tsinghua.edu.cn pypi.tuna.tsinghua.edu.cn mirrors.ustc.edu.cn
            mirrors.cloud.tencent.com rsproxy.cn goproxy.cn pub.flutter-io.cn
            storage.flutter-io.cn hf-mirror.com"""
        for preset in PRESETS:
            rules = compile_rules(preset)
            cn, other = ("DIRECT", "PROXY") if preset == "mainland" else ("PROXY", "DIRECT")
            for category, hosts in sources.items():
                for host in hosts.split():
                    with self.subTest(preset=preset, category=category, host=host):
                        self.assertEqual(domain_target(rules, host), other)
            for host in domestic.split():
                self.assertEqual(domain_target(rules, host), cn, host)

    def test_regional_services_and_desktop_helpers(self):
        china = """open.bigmodel.cn chatglm.cn token-plan-cn.xiaomimimo.com
            tokenhub.tencentmaas.com token.sensenova.cn flowus.cn jianguoyun.com
            music.163.com v3.douyinvod.com yuanshen.com"""
        international = """api.z.ai token-plan-sgp.xiaomimimo.com token-plan-ams.xiaomimimo.com
            tokenhub-intl.tencentcloudmaas.com api.friendli.ai api.tavily.com
            app.clickup.com static.figmausercontent.com cdn.modrinth.com steamusercontent.com"""
        for preset in PRESETS:
            direct, proxy = ("DIRECT", "PROXY") if preset == "mainland" else ("PROXY", "DIRECT")
            rules = compile_rules(preset)
            for hosts, target in ((china, direct), (international, proxy)):
                for host in hosts.split():
                    self.assertEqual(domain_target(rules, host), target, host)
            for system in SYSTEMS:
                names = read(f"applications/{system}.yaml")
                rendered = compile_rules(preset, apps=system)
                processes = [r for r in rendered if r.startswith("PROCESS-NAME,")]
                expected = [f"PROCESS-NAME,{name},{target}"
                            for region, target in (("china", direct), ("international", proxy))
                            for name in names[region]]
                self.assertCountEqual(processes, expected)

    def test_apps_follow_domains_and_precede_geography(self):
        for system, names in {
            "windows": ("Douyin.exe", "Claude.exe"),
            "macos": ("WeChat", "Cursor"),
            "linux": ("wechat", "codex"),
        }.items():
            for preset in PRESETS:
                rules = compile_rules(preset, apps=system)
                targets = ("DIRECT", "PROXY") if preset == "mainland" else ("PROXY", "DIRECT")
                for name, target in zip(names, targets):
                    pos = rules.index(f"PROCESS-NAME,{name},{target}")
                    self.assertLess(rules.index(f"DOMAIN-SUFFIX,github.com,{targets[1]}"), pos)
                    self.assertLess(pos, len(rules) - 3)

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
