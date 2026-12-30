# 从零部署 Qiuqiu Radar

推荐单用户部署。以下以 Debian 12、Python 3.11、systemd 和 macOS 客户端为例。浏览器只需 SSH，Antigravity 插件还需要 Node.js 22、npm 和 Bash。服务端用 Python 标准库采集，Pillow 负责生成头像缩略图。

## 1. 获取 OKX Onchain OS 凭据

打开 [Onchain OS Developer Portal 指南](https://web3.okx.com/onchainos/dev-docs/home/developer-portal)，按提示登录开发者门户、创建项目并生成用于 Open API 的 API Key。保存 API Key、Secret Key 和创建时设定的 Passphrase。请使用 Web3 行情接口凭据。无需交易所交易权限、钱包助记词或私钥。

确认项目能访问 [Signal List](https://web3.okx.com/onchainos/dev-docs/market/market-signal-list) 和 [Address Tracker Trades](https://web3.okx.com/onchainos/dev-docs/market/market-portfolio-address-tracker-trades)。若启用 IP 白名单，填写服务器公网出口 IP。检查套餐额度和接口限流。服务端将 OKX 请求启动间隔限制为至少 1.08 秒。启用全模块时需留意配额。目标轮询间隔为发射台 25 秒、聪明钱 30 秒、地址池 15 秒。请求排队、限流与网络耗时会延长实际间隔。

发射台还需要 [Trenches tokenList](https://web3.okx.com/ja/onchainos/dev-docs/market/market-memepump-get-token-list)、price-info 和 [token advanced-info](https://web3.okx.com/zh-hans/onchainos/dev-docs/market/market-token-advanced-info)。程序使用 X 的公开 oEmbed 接口核对原帖，通过 GoPlus token_security 查询候选代币的税和蜜罐标记。发送给这两个补充接口的分别为公开原帖路径和公开代币合约，不传钱包名单或 API 密钥。接口无结果会保留待核状态。

| 配置项 | 填写内容 |
|---|---|
| OKX_API_KEY | 项目 API Key |
| OKX_SECRET_KEY | 与 Key 配对的 Secret Key |
| OKX_PASSPHRASE | 创建该 Key 时的口令 |
| PUSH | 0 关闭 Telegram，1 开启 |
| TG_BOT_TOKEN | BotFather 发放的机器人令牌 |
| TG_CHAT_ID | 目标私聊数字 ID |

## 2. 服务端安装

在服务器执行，以下命令假设使用有 sudo 权限的账户。

```bash
sudo apt-get update
sudo apt-get install -y git python3 python3-pil curl
git clone https://github.com/wesson9527/qiuqiu-radar.git
cd qiuqiu-radar
python3 app/test_radar.py
python3 app/test_strategy.py
id qiuqiu >/dev/null 2>&1 || sudo useradd --system --no-create-home --shell /usr/sbin/nologin qiuqiu
sudo install -d -m 755 /opt/qiuqiu
sudo install -m 644 app/*.py app/*.html app/*.js app/*.css app/*.svg /opt/qiuqiu/
sudo install -m 644 qiuqiu-os.service /etc/systemd/system/
sudo test -e /etc/qiuqiu.env || sudo install -m 600 qiuqiu.env.example /etc/qiuqiu.env
sudoedit /etc/qiuqiu.env
```

将三个 OKX 值填入单引号内。先保持 PUSH=0。用 systemd EnvironmentFile 格式填写，每行一项，不写 export。请勿把密钥放入插件、浏览器、命令行参数或 Git。

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now qiuqiu-os
sleep 45
sudo systemctl is-active qiuqiu-os
curl -fsS http://127.0.0.1:8766/data | python3 -c 'import json,sys; d=json.load(sys.stdin); print({c:(len(f["rows"]),d["now"]-f["t"]) for c,f in d["feeds"].items()})'
```

结果应含 56、8453、196。也可在网页查看发射台扫描数和待核原因。每个值分别表示记录数和距上次成功采集的秒数。没有新信号时记录时间可能很早。服务只绑定 127.0.0.1，状态在 /var/lib/qiuqiu/state.json，由服务账户管理。切勿直接暴露 8766 或使用公开反向代理，能连接端口的本机进程可读取并修改名单。

## 3. 从电脑连接

在自己的电脑上，将 user@your-server 替换为 SSH 账户与主机，保持终端运行。

```bash
ssh -NT -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 127.0.0.1:18766:127.0.0.1:8766 user@your-server
```

浏览器打开 [球球雷达](http://127.0.0.1:18766/)。点击 X Layer 核对单链视图。打开「我的地址池」，每行填一个 0x 开头、后接 40 位十六进制字符的钱包地址，可用空格附加最多 32 字的备注。保存后约 15–60 秒查看三链查询状态。每组单独设置窗口和门槛，三组合计最多 20 个不同钱包。至少需要与门槛相同数量的地址。名单同时用于三链，按链分别计数。保存会重置买入窗口，过往提醒按原保留期展示。断开隧道只影响本地查看。

<a id="telegram"></a>
## 4. 接入 Telegram Bot

1. 在 Telegram 打开官方 [@BotFather](https://t.me/BotFather)，发送 `/newbot`，依提示创建专用机器人，保存令牌。私聊新机器人并发送 `/start`。
2. 在可信电脑的仓库根目录运行下面的脚本。令牌通过隐藏输入读取，不写入文件。第一条命令调用 [getUpdates](https://core.telegram.org/bots/api#getupdates)，从最近消息列出私聊 ID 和名称。核对自己的账户。已经启用 webhook 或有其他程序读取更新的机器人可能取不到消息，请用专用机器人。
3. 第二条命令输入同一令牌及确认好的数字 ID，输入 y 后才会向该私聊发送一条测试。

```bash
python3 telegram_setup.py
python3 telegram_setup.py --test
```

4. 在服务器执行 `sudoedit /etc/qiuqiu.env`，填入 TG_BOT_TOKEN、TG_CHAT_ID 并设置 PUSH=1。保存后执行下面的命令。

```bash
sudo systemctl restart qiuqiu-os
curl -fsS --retry 5 --retry-connrefused http://127.0.0.1:8766/data | python3 -c 'import json,sys; print("PUSH",json.load(sys.stdin)["push"])'
```

正常显示 PUSH True。新事件到达后，「提醒复盘」会标出 Telegram 接口是否接受。消息包含币名、链、市值、地址数和可复制 CA，平台信号附买入额，自选信号附窗口和买家备注。关闭推送改回 PUSH=0 并重启。

<a id="plugin"></a>
## 5. 安装 Antigravity 插件

在本机安装 Node.js 22，确保 node 可由 Antigravity 的运行环境找到。以下命令在本机新目录执行。插件构建时打包 MCP SDK，运行时不需要 npm 依赖目录。已自行调整过插件时请先备份目标目录。

```bash
git clone https://github.com/wesson9527/qiuqiu-radar.git
cd qiuqiu-radar
npm ci
npm run build
dest="$HOME/.gemini/config/plugins/qiuqiu-radar"
mkdir -p "$dest"
cp -R plugin/. "$dest/"
chmod +x "$dest/bin/radar"
```

本项目使用 Antigravity 的 MCP Apps 面板入口。保持第 3 步的隧道连接，重新加载插件或重启 Antigravity，打开「球球雷达」。检查平台信号、地址监控与侧栏宽度。若客户端没有发现此插件目录，请按客户端的插件导入功能选择构建后的 plugin 目录；不支持 MCP Apps 的客户端可使用浏览器面板。

插件顶部提供网页版按钮。宿主声明支持全屏时还会提供全屏入口。浏览器可用面板的全屏按钮。头像从 OKX 静态域名加载并在服务内缓存，初次启动请等待缩略图生成。缺图或未安装 Pillow 时显示首字。

插件优先访问 127.0.0.1:18766。可选在插件进程环境设置 QIUQIU_SSH 为自己的 SSH 配置别名，隧道不可用时会通过免交互 SSH 在服务端执行 curl。仅在自己信任的主机上启用。插件不需要 OKX 或 Telegram 密钥。

## 6. 排查与升级

- 服务未更新时运行 `sudo journalctl -u qiuqiu-os -n 30 --no-pager`。日志中链 ID 后的 True 代表地址查询，False 代表平台查询。检查时间同步、IP 白名单、凭据和配额。平台超过 90 秒或已配置的地址查询超过 60 秒未成功，面板提示等待更新。
- 地址规则保存失败时检查重复行、格式和数量。不同窗口同时编辑时服务会拒绝过期版本。先复制未保存的内容，再刷新并重新编辑。
- 插件离线先核对浏览器面板与隧道。Telegram 不到达时先检查复盘记录、启动时间、冷却时间及专用机器人测试。勿把完整 /data 或配置文件发到公开 issue。
- 升级时在服务器仓库执行 git pull --ff-only，重新执行第 2 步复制应用与 service 文件的命令，保留 /etc/qiuqiu.env 和状态目录。执行 sudo systemctl daemon-reload 和 sudo systemctl restart qiuqiu-os。插件升级在本机重新构建和复制。停止服务用 sudo systemctl disable --now qiuqiu-os。
