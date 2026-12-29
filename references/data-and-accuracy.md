# 数据、身份及准确性

## 已配置的本地工作副本

`AppContext` 为已配置的 CLI 提供本地查询上下文。诊断时按需核对路径和访问情况。配置文件、授权资料及工作副本应留在本机。

CLI 的查询工作副本可能随本地同步和缓存更新而变化。使用多个账号时，应核对工作副本对应的账号和最新消息日期。对工作副本执行只读查询。

版本不同，联系人函数选择的本地副本也可能不同。如果群名、群昵称或成员数过期，核对联系人副本的来源与新鲜度。有更新的授权副本时，从该副本查询。

## 分片、解压和身份

入口源码为 `wechat_cli/core/contacts.py`、`messages.py`、`context.py`、`db_cache.py`。

- 消息分片使用 `message/message_数字.db` 对应的本地可读副本。
- 一个会话可跨多个分片。`resolve_chat_context()` 返回 `message_tables`，查询完整历史时应覆盖列表中的各副本。
- 表的核心列：`local_id,local_type,create_time,real_sender_id,message_content,WCDB_CT_message_content`。按需先核对实际schema，不能跨版本盲用。
- 每个分片的 `Name2Id.rowid -> user_name` 将real_sender_id映射到账号。不同分片分别加载，不跨库混用数字ID。
- 当 `WCDB_CT_message_content == 4` 且正文是bytes时，用 `decompress_content()` 解Zstandard压缩。SQL在压缩前匹配正文会漏检。
- 群消息正文可有 `username + ':\n'` 前缀，解析器能移除。拍一拍base49/sub62可从XML的 `fromusername` 恢复发起人。
- `local_type`的低32位为base_type，高32位为sub_type。不要把所有49都认作链接或文件。
- 私聊显示 `me` 依赖当前账号识别；统计时用 `get_self_username()`，不要靠显示名“我”或固定昵称猜身份。

新增分析脚本采用SQLite只读URI `Path(path).resolve().as_uri() + '?mode=ro'`，并设置 `PRAGMA query_only=ON`，只查询缓存副本。复用一次AppContext和连接完成批量查询，不为每个关键词重启CLI。

## 群改名与人改昵称

CLI `resolve_username()`按账号、精确显示名、显示名包含依次解析；包含匹配可能只选第一个候选。`contacts --query`匹配昵称和备注，而resolver使用当前显示名，因此搜索找到昵称后应传返回的username，避免昵称被备注遮蔽。

群改名不改变 `@chatroom` ID和对应历史表；查到群ID后按ID查询。CLI没有完整的旧群名别名注册功能。Agent索引另有群名及别名处理，要使用时先读其当前实现。找不到旧名字时检查当前联系人、session及可用的历史别名，不能宣称历史聊天丢失。

成员以稳定username归并，再映射当前群昵称。群昵称来源为 `chat_room.ext_buffer` protobuf，本地 `get_group_members()` 已支持解析，显示顺序为群昵称、公开微信昵称、username。报告脱敏时最后一步改用匿名编号，不展示username。改名不把旧发言拆成两人；同名不同账号不能合并；换号是否为同一人需要额外证据。

群成员名单只代表当前本地快照，不能反推出几个月前的完整名单。离群者的消息单列，不能算作当前名单漏映射。

## 检索与聚合的真实限制

CLI `search`：SQL `message_content LIKE '%keyword%'`；没有语义检索或模型扩词，`%`和`_`带SQL通配符含义，压缩文本漏匹配，返回预览最多300字符。它适合定位线索；找全通知时从限定日期history/结构化数据解压后匹配多个词，再补上下文。

`stats`：total包含所有原始类型（包括系统/撤回）；每分片先取top20发送者再合并，最后返回top10；还会吞掉部分查询异常。不能用其结果证明完整排名、全部成员覆盖或准确活跃人数。

`history`：读取全部相关分片但不提供跨分片重叠的显式去重保证，也不是一致性快照。精确统计检查重复和实际schema中的服务端消息ID；没有可靠全局ID时保留分片/表/local_id的来源标识，并检查重复证据，不只按正文相同删记录。同一个人同一秒发相同文本也可能是两条真实消息。

`members`：JSON中的display_name已选择群昵称，但remark及owner等字段依然可能包含私人备注；text分支当前有未定义变量m的问题。用JSON构建白名单字段报告。

`scripts/export_group_messages.py`：已有CSV导出，但默认全量、含账号/备注，且clean_text传local_type=0、49标签粗糙；不能直接作为拍一拍归因和脱敏报告的权威实现。复用前检查并适配。

## 故障定位

| 症状 | 首先检查 |
|---|---|
| 找不到聊天对象 | 联系人候选、备注遮蔽昵称、群改名、当前contact副本、精确username |
| 找到联系人但无消息 | 全部分片、该账号本地是否同步过历史、配置是否指向预期账号 |
| 手机很多，CLI零/很少 | 压缩正文LIKE漏检、时间范围、offset、limit、误用联系人或sender条件 |
| 群人数或昵称旧 | 联系人工作副本来源和微信本地同步状态 |
| 非文本无法归因 | 类型拆位、分片Name2Id、群前缀、拍一拍fromusername |
| 查询长时间无输出 | 首次准备工作副本或跨分片扫描；先查看现有进程状态 |
| 乱码/JSON解析失败 | UTF-8、中文参数、stderr与stdout分离、工具输出截断 |
| 版本号没变但行为不同 | 本地未提交修复；读当前文件和git diff，不只看版本字符串 |

如果授权的本地工作副本不可用，说明实际错误和查询覆盖范围。恢复现有配置后再核对数据。
