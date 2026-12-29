---
name: wechat-cli-local
description: 使用已配置的本地 WeChat CLI 查询微信联系人、私聊和群聊历史，检索通知，统计群成员活跃度及邀请入群人数，并导出本地记录。
---

# 本地 WeChat CLI

复用用户已配置、已授权的本地 WeChat CLI。用户询问近期私聊、群通知、邀请入群或群成员活跃度时，先确定时间范围和会话。常规查询和统计在本地完成。

## CLI 来源与署名

本技能依赖开源 WeChat CLI。原始发布提交署名为 **canghe**，当前公开仓库为 `huohuoer/wechat-cli`，采用 Apache License 2.0。[CLI 仓库](https://github.com/huohuoer/wechat-cli) · [初始提交](https://github.com/huohuoer/wechat-cli/commit/e64006bafe3f858a5593ec58783cf478f9df3481) · [许可证](https://github.com/huohuoer/wechat-cli/blob/main/LICENSE)

CLI 的项目文档也致谢了 **ylytdeng** 的 `wechat-decrypt` 项目，确认了底层数据解析工作的来源。

## 使用方式

将整个 `wechat-cli-local` 目录放进技能目录，保留 `agents/`、`references/` 和 `scripts/`。技能复用现有 CLI 配置。CLI 项目根目录包含 `entry.py`、`wechat_cli/` 和已安装 CLI 依赖的 `.venv/`。虚拟环境解释器在 Windows 上是 `.venv/Scripts/python.exe`，在 Linux 和 macOS 上是 `.venv/bin/python`。

从技能仓库根目录运行下面的示例。将 `WECHAT_CLI_ROOT` 改为你的 CLI 项目路径。脚本会选用该项目的虚拟环境，将子进程设置为 UTF-8，并返回 CLI 的退出码。

```powershell
$env:WECHAT_CLI_ROOT = 'C:/path/to/configured-wechat-cli'
$runner = Join-Path (Get-Location) 'scripts/run_wechat.py'
$python = 'python'
& $python $runner -- --version
& $python $runner -- contacts --query '联系人姓名' --limit 20 --format json
& $python $runner -- history '已确认的账号标识' --limit 120 --format json
if ($LASTEXITCODE -ne 0) { throw 'WeChat query failed' }
```

`--` 前是脚本参数，后面逐项传递 CLI 参数。`--root 'CLI项目根目录'` 优先于 `WECHAT_CLI_ROOT`。如果技能作为子目录放在 CLI 项目里，脚本也可以自动识别上层的 CLI 项目。从其他位置调用时，将 `$runner` 改为脚本的实际路径。CLI 也支持通过 `WECHAT_CLI_CONFIG` 指定已有配置文件。

输出较长时，可以写入 Git 仓库外的本地目录并打印计数。

```powershell
$exportPath = Join-Path ([System.IO.Path]::GetTempPath()) 'wechat-query.json'
& $python $runner --output $exportPath --summary -- history '已确认的账号标识' --limit 500 --format json
```

`--summary` 只减少终端输出，保存文件仍是原始内容，可能包含备注、账号、正文或二维码。已存在的输出文件默认拒绝覆盖，覆盖需要显式传入 `--overwrite`。

## 查询决策

1. **明确时间与对象。** 用当前用户时区解释“最近”“本月”；通常从最近 100–200 条开始，发现半截话题再补上下文。查联系人先 `contacts --query`，核对昵称/备注，取稳定 `username` 后再查 history。同名有多个候选时根据现有线索识别；仍有歧义才问用户。
2. **先选窄范围。** 单群用 `history` / `search --chat`；近期会话用 `sessions`；当前成员用 `members --format json`。命令、默认值和输出见 [commands.md](references/commands.md)。不要拿默认20条搜索结果当完整统计。
3. **检查覆盖。** 查看 `failures`、返回条数、最早/最晚时间以及聊天类型。分页需要覆盖同一范围；把结束时间固定后查询，降低实时新消息造成的偏移。输出发生工具截断时先落文件再解析，不从可见片段人工数人数。
4. **分清检索与全文。** CLI `search` 当前直接对原始 `message_content` 做 SQL LIKE，压缩正文会漏；仅支持关键词包含，不会自动生成同义词。零命中不能推出不存在。需要召回保障时，按日期读取完整历史、解压后在本地匹配多个关键词；跨群大量检索可使用已核对新鲜度的 Agent 索引。见 [data-and-accuracy.md](references/data-and-accuracy.md)。
5. **按稳定身份统计。** 群按 `username`（常以 `@chatroom` 结尾），成员按账号 `username`；昵称只用于显示。改昵称之前的消息仍属于同一账号。不要把不同数据库里的 `real_sender_id` 当跨库主键。
6. **给出可核验结论。** 回答包含实际记录日期、查询范围、结论及必要原文短引。区分对方与 `me`、明确事实与推测。图片占位符无法支持对图中内容的解释；计数非文本不需要识图。

## 按任务读取参考

- 日常联系人、私聊、群聊、时间分页、导出与命令参数：[commands.md](references/commands.md)。
- 压缩正文、数据库分片、缓存新鲜度、改名、隐私、精确聚合：[data-and-accuracy.md](references/data-and-accuracy.md)。
- 完整活跃度榜、未发言成员、邀请入群去重、跨群检索与分析：[workflows.md](references/workflows.md)。

## 运行与数据边界

脚本调用已配置 CLI 的查询、统计和导出命令。以当前 CLI 的 `--help` 核对参数。使用 CLI 提供的本地可读副本进行查询。保管好配置、凭据、工作缓存和导出文件，避免放进 Git 工作区。

`new-messages` 会更新多个 session 共用的游标，且每个会话只返回最新摘要；不适合作为完整增量采集器。普通“看看最近聊什么”使用 `history`。

分享统计结果时只保留任务需要的字段。需要隐藏成员身份时使用匿名编号。`members` 的成员对象和 `owner` 字段可能含私人备注，应先整理为适合分享的汇总结果。
