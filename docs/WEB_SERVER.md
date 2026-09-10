# 私人 Web 服务

## 一条命令部署

已安装 Docker 的机器，在项目目录运行：

```bash
docker compose up -d --build
```

浏览器在本机打开 `http://127.0.0.1:18000`。Compose 默认把容器的 `8000` 端口映射到宿主机的 `0.0.0.0:18000`。停止与查看日志：

```bash
docker compose down
docker compose logs -f
```

Docker 命名卷 `stardew-data` 仅保存 Agent 的服务端配置，容器升级后仍保留。存档与报告不会写入该卷；`docker compose down` 不会删除它（只有显式加 `-v` 才会删除）。

只允许本机访问时使用 `STARDEW_BIND_IP=127.0.0.1`；需要换宿主机端口时设置 `STARDEW_PUBLISHED_PORT`。Agent 登录密钥由 `STARDEW_AGENT_ACCESS_KEY` 提供，未设置或为空时默认使用 `admin`。局域网或公网部署前应换成长随机密钥，并在公网入口启用 HTTPS：

```bash
STARDEW_BIND_IP=127.0.0.1 \
STARDEW_PUBLISHED_PORT=18000 \
STARDEW_AGENT_ACCESS_KEY='替换为你的长随机密钥' \
docker compose up -d --build
```

## 不使用 Docker

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
STARDEW_AGENT_ACCESS_KEY='替换为你的长随机密钥' STARDEW_HOST=0.0.0.0 stardew-web
```

环境变量：

| 名称 | 默认值 | 作用 |
|---|---|---|
| `STARDEW_HOST` | `127.0.0.1` | 监听地址；局域网访问用 `0.0.0.0` |
| `STARDEW_PORT` | `8000` | 监听端口 |
| `STARDEW_DATA_DIR` | `~/.config/stardew-save-tool` | Agent 配置目录 |
| `STARDEW_SECURE_COOKIE` | 自动 | HTTPS 反代场景可设为 `1` |
| `STARDEW_AGENT_ACCESS_KEY` | `admin` | 隐藏 Agent 的登录密钥；对外部署前应覆盖 |

`STARDEW_BIND_IP`（默认 `0.0.0.0`）和 `STARDEW_PUBLISHED_PORT`（默认 `18000`）只控制 Compose 的宿主机端口映射。

## 功能与数据路径

- `/`：存档解析。浏览器以原始请求体发送存档，后端全内存读取，不创建 multipart 临时文件或上传目录；请求结束释放原始字节。可预览 HTML，并下载 HTML、Markdown、JSON。
- `/predictor`：存档事件预测。纯浏览器 JavaScript 读取，文件从不发送到后端。
- `/_valley-agent`：隐藏的星露谷 Agent 入口，不在公开导航中；使用 `STARDEW_AGENT_ACCESS_KEY` 配置的访问密钥登录。
- `/_valley-agent/admin`：模型与代理管理，只能在登录会话内访问。

Agent 管理页采用 OpenAI Chat Completions 兼容接口。只填写纯域名 `https://HOST` 时会自动使用 `/v1`；只要已填写路径（例如 `https://HOST/ronglin/v1`），该路径就会原样保留，不会再重复追加 `/v1`。保存后浏览器只会看到 `cpa******vip` 形式的脱敏域名，协议、端口、路径均被删除。API Key 永远不返回前端；配置文件权限为 `0600`。更换 Base URL 或当前使用的代理路径时必须重新填写 Key，未填写会自动清除旧 Key，避免旧凭据被发送到新目标。

“获取模型”会调用该 API 根路径下的 `/models`，结果显示在独立选择框中。列表加载后保持在“请选择一个模型”，不会擅自覆盖手工填写的 Model；只有明确选择某一项时才会复制到 Model 输入框。

如本机代理是 `http://127.0.0.1:7890`：

- 直接运行服务时，在管理页填写该地址；
- Docker Desktop 或本项目 compose 中填写 `http://host.docker.internal:7890`。

## 反向代理

单人局域网使用可以直接运行。需要公网访问时，应在前面放置 Caddy/Nginx 并启用 HTTPS，同时设置 `STARDEW_SECURE_COOKIE=1`。以下示例对应 Compose 默认发布端口 `18000`；直接运行 `stardew-web` 时改为 `8000`：

```caddyfile
HOST {
    reverse_proxy 127.0.0.1:18000
}
```

## Agent 上下文与 Wiki

对话页的文件选择器显示全部文件，因此可以直接选择与存档目录同名的无扩展名完整存档，也可以选择 UTF-8 Markdown。原始存档只在内存中解析成精简规划版；较长 Markdown 会按当前问题挑选相关章节，避免把完整报告一次性塞给模型而引发上下文超限或网关 504。

每个登录会话只保留一个内存上下文：载入新文件会立即替换旧文件，正常离开 Agent 页面时浏览器会请求删除；若浏览器崩溃或网络中断导致删除请求未送达，则由 24 小时 TTL 兜底回收。上下文和上传原始字节均不写盘。页面只在当前标签页内维护一段对话历史，回答通过 SSE 流式传输并安全渲染常用 Markdown，同时限制回传的最近消息数量和单条长度。流式输出默认自动跟随到底部；用户上翻后立即暂停，重新滚到底部才恢复。

每次提问都会把识别到的中文游戏主题映射成英文词条，再检索[英文官方 Stardew Valley Wiki](https://stardewvalleywiki.com/Stardew_Valley_Wiki)；回答下方显示实际使用的页面来源。


## 新增本地工具

导航提供 `/volcano`（火山地牢）和 `/crops`（作物利润），既有 `/predictor` 支持拖拽存档。工具所需 JS、WASM、图标都包含在 Python 包和 Docker 镜像中，不依赖外站加载。火山页面的 CSP 允许本地 WebAssembly 编译；反向代理若另设 CSP，应保留该页的 `wasm-unsafe-eval`。

升级后重新执行 `docker compose up -d --build` 即可。计算规则、支持版本和测试方式见 [WEB_TOOLS.md](WEB_TOOLS.md)。
