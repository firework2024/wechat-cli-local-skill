# CLI 命令参考

以下是已配置 CLI 的查询和导出命令。不同版本的行为可能有差异，以当前 `--help` 为准。示例里的命令可接在脚本的 `--` 后。通过 `--config '路径'` 指定已有配置时，将该选项放在子命令前。也可以设定 `WECHAT_CLI_CONFIG`。

## 命令与限制

| 命令 | 用法 | 关键行为 |
|---|---|---|
| `--version` / `--help` | 顶层参数 | 不需读取聊天正文；当前版本字符串为0.2.4，不能据此判断本地补丁 |
| `contacts` | `--query '姓名' --limit 20 --format json` | 默认最多50；query匹配昵称、备注、username；未过滤结果不等于好友名单 |
| `contacts` | `--detail 'username' --format json` | 类型、昵称、备注、alias等；存在敏感字段 |
| `sessions` | `--limit 20 --format json` | 最近会话，含 `username,is_group,timestamp,last_message`；time不带年份，用timestamp核验 |
| `history` | `'username' --limit 120 --offset 0 --format json` | 默认50；当前不设limit最大值；最近一页内部按时间升序显示 |
| `search` | `'关键词' --chat 'username' --limit 100 --offset 0` | 默认20，最大500；可重复 `--chat`；默认全局；原始内容LIKE有压缩漏检 |
| `members` | `'群username' --format json` | 当前成员名单；返回 `members,member_count,owner`；用JSON，当前text分支存在未定义变量m的问题 |
| `stats` | `'username' --format json` | 指定范围的总数、类型、小时分布及top_senders；仅粗览，不用于完整排名 |
| `export` | `'username' --format markdown --limit 500 --output '绝对路径'` | markdown/txt；默认最多500条，只有limit、没有offset；会覆盖指定已有文件；不自动建立父目录 |
| `unread` | `--limit 50 --format json` | 未读会话摘要，不改变微信客户端未读状态 |
| `new-messages` | `--format json` | 更新 `~/.wechat-cli/last_check.json`；每会话最新摘要，不是逐条新消息 |
| `favorites` | `--query '关键词' --type article --limit 20` | 收藏；type为text/image/article/card/video，与消息type不是同一套 |

`contacts/sessions/history/search/members/stats/unread/new-messages/favorites` 支持 `--format json|text`，默认JSON。`export` 使用markdown/txt。

## 时间、类型和分页

`history/search/stats/export` 支持：

```text
--start-time '2026-10-01' --end-time '2026-10-17 12:00:00'
```

时间支持 `YYYY-MM-DD`、`YYYY-MM-DD HH:MM`、`YYYY-MM-DD HH:MM:SS`。只写结束日期时包括当天23:59:59。实现使用执行机器本地时区，换机器运行前核对与用户的Asia/Shanghai一致。指定小时分钟的结束值不是整分钟末尾。

`history/search` 消息type选项：`text,image,voice,video,sticker,location,link,file,call,system`。`link` 实际匹配base_type49的所有子类型，包括文件和拍一拍；`file`只匹配49/6。CLI没有单独的 `pat` / `recall` type选项。

分页选择最新的 `offset + limit` 条，再取目标页，最后在该页内时间升序显示。例：120条返回页的第一条早于最后一条，但仍是“最新120条”，不是最早120条。下一页用offset120，保存后按时间合并。若刚好返回limit条，应继续请求下一页，不能据此认为已经查完。

## 输出结构

- `history`：`chat,username,is_group,count,offset,limit,start_time,end_time,type,messages,failures`。messages 是格式化字符串数组。
- `search`：`scope,keyword,count,offset,limit,start_time,end_time,type,results,failures`。count只是本页数，不是完整命中量；results正文超过300字符会被裁剪。
- `members`：`group,username,member_count,owner,members`；每个成员有 `username,nick_name,remark,group_nickname,display_name,display_name_source`。
- `stats`：统计字段由当前commands/stats.py包装，核心为 `total,type_breakdown,top_senders,hourly`。

不要用冒号切分history字符串来恢复发送者：昵称、正文、XML和引用都可能含冒号。准确计数需要结构化数据库记录。

## 长输出与命令例子

```powershell
& $python $runner -- contacts --query '某同学' --format json
& $python $runner -- history '已确认的username' --limit 150 --format json
& $python $runner -- search '截止' --chat '已确认的群username' --start-time '2026-10-01' --limit 100 --format json
$exportPath = Join-Path ([System.IO.Path]::GetTempPath()) 'wechat-system-records.json'
& $python $runner --output $exportPath --summary -- history '已确认的群username' --type system --limit 10000 --format json
```

runner中 `--summary` 要求stdout是JSON；export或帮助输出不使用summary。用于脚本处理时可直接 `json.loads(stdout)`；PowerShell则在成功退出后将捕获行用换行连接，再 `ConvertFrom-Json`。stderr独立处理，不能混进JSON。
