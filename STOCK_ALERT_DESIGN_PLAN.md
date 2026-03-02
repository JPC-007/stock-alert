# A股 WL 预警服务设计方案（ECS 独立部署）

## 目标定义
1. 在同一台 ECS 上建设一个独立的“股票预警服务”，与现有项目完全隔离。
2. 覆盖沪市主板、深市主板、创业板，约 6000+ 股票。
3. 计算每只股票“近 12 个月周线最低价 WL”。
4. 当 `当前价 <= WL` 时发送短信，内容含“股票名、代码、当前价、WL”。

## 边界与范围
1. 本方案只做 A 股现货预警，不含港股/美股。
2. 不做自动交易，只做监控与通知。
3. 实时性目标为“分钟级”，非毫秒级。

## 总体架构
1. 独立部署目录：`/opt/stock-alert`。
2. 独立运行环境：Python 3.11 + 虚拟环境。
3. 独立数据库：MySQL 8（推荐）或 PostgreSQL。
4. 独立任务调度：`systemd + cron/timer`。
5. 独立短信通道：阿里云 SMS（Dysmsapi）。
6. 独立日志与监控：`/var/log/stock-alert`。

## 技术选型
1. 语言与框架：Python（数据抓取生态好）。
2. 数据源：主用 TuShare Pro（稳定、字段规范），备选 AKShare。
3. 数据库 ORM：SQLAlchemy（可选）或直接 SQL。
4. HTTP 客户端：`httpx`。
5. 调度：系统级定时任务优先，避免引入重型中间件。
6. 短信 SDK：阿里云官方 Python SDK。

## 核心模块设计
1. `symbol_sync`：同步股票基础信息（代码、名称、市场、上市状态）。
2. `weekly_bar_sync`：同步近 60 周周线 low。
3. `wl_calc`：计算并更新 `WL=min(low_52w)`。
4. `price_watch`：交易时段轮询当前价，判断触发条件。
5. `sms_notifier`：发送短信并记录回执。
6. `dedup_guard`：同一股票同一交易日只发一次。
7. `job_audit`：记录每次任务运行结果与错误。

## 数据库表设计（建议）
1. `stocks`：`code`、`name`、`market`、`board`、`status`、`updated_at`。
2. `weekly_bars`：`code`、`week_end_date`、`low`、`source`、唯一键(`code`,`week_end_date`)。
3. `stock_metrics`：`code`、`wl_12m`、`wl_asof_date`、`updated_at`。
4. `alert_rules`：`code`、`enabled`、`rule_type`（默认 `lte_wl`）。
5. `alert_events`：`code`、`trade_date`、`trigger_price`、`wl_12m`、`sms_status`、唯一键(`code`,`trade_date`,`rule_type`)。
6. `job_runs`：`job_name`、`start_time`、`end_time`、`status`、`error_msg`、`processed_count`。

## 任务编排
1. 每日 08:30：同步股票池（增量）。
2. 每日 18:00：同步周线并重算 WL。
3. 交易时段 1-5 分钟一次：监控价格并触发短信。
4. 每日 16:00：归档当日触发记录与健康检查。
5. 每周日：全量校验一次 52 周数据完整性。

## 触发与去重规则
1. 触发条件：`current_price <= wl_12m`。
2. 去重条件：同股票同交易日仅发送一次。
3. 恢复重触发：下一交易日若仍满足条件可再次发送。
4. 可扩展条件：跌破 WL x%（如 `<= 0.99 * WL`）防抖。

## 短信方案
1. 模板变量：`name`、`code`、`price`、`wl`、`time`。
2. 发送记录：请求参数、返回码、BizId、失败原因。
3. 重试策略：仅对可重试错误重试 2-3 次。
4. 限流策略：单分钟发送上限，防止异常行情导致风暴。

## 可靠性与风控
1. 数据源容错：主源失败自动切换备源。
2. 任务幂等：所有写入使用 `upsert`。
3. 一致性校验：每日抽样比对 WL 计算结果。
4. 失败告警：任务失败写日志并发送管理员通知。
5. 交易日历：接入交易日判断，节假日不跑盘中任务。

## ECS 部署结构
1. `/opt/stock-alert/app`：业务代码。
2. `/opt/stock-alert/config`：`.env` 与配置。
3. `/opt/stock-alert/scripts`：任务入口脚本。
4. `/var/log/stock-alert`：运行日志。
5. `systemd`：`stock-sync.service`、`stock-watch.service`、对应 timer。

## 安全设计
1. 阿里云 AK/SK 放入环境变量，不写入代码仓库。
2. 数据库最小权限账号。
3. 出站白名单仅允许必要 API 域名。
4. 日志脱敏（手机号、密钥、AK）。
5. 服务器只开放必要端口（SSH + 可选管理端口）。

## 性能预估（6000 股票）
1. 符号同步与周线计算：分钟级到十几分钟。
2. 盘中监控：取决于行情接口批量能力，建议分批并发。
3. 单机可承载，后续可按“抓取层/计算层”拆分扩展。

## 验收标准
1. 成功入库 6000+ 股票基础信息。
2. 100% 股票有 `wl_12m` 且有更新时间。
3. 模拟价格触发时，短信在 1 分钟内送达。
4. 同股票同交易日不重复短信。
5. 任一任务失败可追踪到日志与错误原因。

## 实施里程碑
1. 第 1 阶段：建库、同步股票池、周线入库。
2. 第 2 阶段：WL 计算与校验。
3. 第 3 阶段：盘中监控与短信联调。
4. 第 4 阶段：上线、压测、稳定性观察。
