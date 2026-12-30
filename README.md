# Qiuqiu Radar · 球球雷达

**依托 OKX Onchain OS 的三链资金雷达**，在一个面板查看 BSC、Base 和 X Layer 的聪明钱、KOL、巨鲸买入信号，也能追踪自己关注的钱包。服务在服务器持续运行，有新信号时通过 Telegram Bot 发到私聊。

[部署与配置](docs/DEPLOY.md) · [接入 Telegram](docs/DEPLOY.md#telegram) · [安装 Antigravity 插件](docs/DEPLOY.md#plugin) · [OKX Onchain OS](https://web3.okx.com/onchainos/dev-docs/home/developer-portal)

![Antigravity 插件三链资金雷达总览](docs/overview.png)

> 以下及上方图片均为实际插件在 MCP 测试宿主中的截图。币名、金额、地址和提醒数均为演示数据。

## 两种信号，各自独立

| | 平台信号 | 我的地址池 |
|---|---|---|
| 数据来自 | [OKX Signal List](https://web3.okx.com/onchainos/dev-docs/market/market-signal-list) | [OKX Address Tracker Trades](https://web3.okx.com/onchainos/dev-docs/market/market-portfolio-address-tracker-trades) |
| 怎么筛选 | 请求聪明钱、KOL、巨鲸三类聚合信号，保留 OKX 的分类与触发人数 | 请求自选地址的买入成交，按链、合约和时间窗口统计独立买家 |
| 更新频率 | 每链约 30 秒一次，每次取最近 50 条 | 名单非空时每链约 15 秒一次 |
| 推送条件 | 启动后出现的新信号 | 默认 120 秒内至少 3 个不同地址买入同一合约 |

链 ID 分别是 BSC 56、Base 8453、X Layer 196。服务端直接签名请求 Onchain OS REST API，无需安装 OKX CLI、接入 GMGN 或导入钱包私钥。只读查询链上数据，无交易功能。独立社区项目，与 OKX 无官方隶属关系。

### X Layer 单链视图

点击链标签缩小范围，搜索币名或完整 CA，点雷达上的圆点查看参与地址。半径表示参与地址数量，颜色表示钱包类别。市值统一用美元 K 表示，取自 API 快照。信号时间和最近一次采集时间分别展示。

![X Layer 资金雷达与合约详情](docs/xlayer.png)

### 自选地址集中买入

在「地址监控」每行粘贴一个 EVM 地址，空格后可加备注。自选地址、早鸟组、同题材快打组独立计数，初始名单为空，合计最多 20 个不同地址，窗口可选 30–900 秒，门槛可选 2–20 个买家。保存后重新计时，清空并保存可停止名单监控。名单会提交给 OKX 查询，备注留在自己的服务内，触发时发往配置的 Telegram 私聊。

例如 A 连买三次，B 买一次，只计两个买家。C 在另一条链买同名币不计入。C 在窗口内买入同链同合约，才达到三人门槛。卖出不计入，也不会从买入人数中扣除。

![地址池编辑、触发门槛和买家进度](docs/watch.png)

### 在 Antigravity 侧栏里看

<img src="docs/sidebar.png" alt="球球雷达窄侧栏" width="350">

支持整页和侧栏，可从右上角打开网页版全屏查看。收藏保存在客户端，沙箱禁用本地存储时仅本次有效。监控规则和推送记录由服务端保存，关闭插件后继续运行。

## 部署入口

1. 在 OKX Onchain OS Developer Portal 创建项目，开通上述两个行情接口。
2. 将服务运行在 Python 3.11+ 的 Linux 主机。用 SSH 把本机 18766 端口转发到服务器回环地址 8766。
3. 浏览器打开 `http://127.0.0.1:18766/`，或者安装仓库中的 Antigravity 插件。
4. 可选接入 Telegram，先确认私聊对象再启用推送。

**[按步骤安装、验证、升级与排错 →](docs/DEPLOY.md)**

## 提醒边界

- 开启推送后，同一来源、同链同合约冷却 30 分钟。平台和自选地址分别冷却。启动前及超过 180 秒的信号不补发。推送失败不会自动重试。复盘页显示最近 24 小时内最多 100 条尝试，关闭推送时不生成提醒记录。
- 使用轮询，接口延迟、限流和高频时最新结果被覆盖都可能造成漏报。面板约每 12 秒读取服务端快照。平台记录可能来自几小时前，请看信号时间。
- 钱包标签由 OKX 提供。系统没有额外验证代币安全性、买家关联关系、流动性或收益率。多个地址可能属于同一操作者。信号仅供研究。
- 单用户设计，无公网登录和访问控制。请仅使用可信主机与私有隧道。不要将地址池、凭据或运行状态提交到代码仓库。
