## 问题综述
- 前端出现 net::ERR_ABORTED、ERR_EMPTY_RESPONSE、ERR_CONNECTION_REFUSED，请求路径集中在 /api/scripts 与 /api/prompt-generators。
- 后端曾出现 sqlite “database is locked”，在热重载过程中易导致短暂不可用，前端代理连接中断。
- 章节创建接口序列化时可能触发惰性加载，造成 500。

## 后端稳定性
- 启用 SQLite WAL、synchronous=NORMAL、busy_timeout，降低并发写入锁冲突（修改 [database.py](file:///Users/bytedance/Downloads/codeproject-main%202/backend/app/models/database.py) 初始化）。
- 修复章节创建返回对象为已预加载关联的 Chapter（selectinload 预加载 episodes.scenes），避免序列化时惰性加载报错（修改 [chapters.py](file:///Users/bytedance/Downloads/codeproject-main%202/backend/app/routers/chapters.py)）。
- 保持 Uvicorn reload，必要时在开发期降低频繁写入的操作以减少重载干扰。

## 端口与代理
- 统一约定后端端口：推荐 8000；若端口占用，临时切换至 8001 并在 Vite 代理同步更新（修改 [vite.config.ts](file:///Users/bytedance/Downloads/codeproject-main%202/frontend/vite.config.ts)）。
- 保留现有 SSE 头部配置，确保 /api/scripts/{id}/generate-audio 等 SSE 流不被代理截断。

## 前端健壮性
- 在 axios 层增加轻量重试与更清晰错误信息：
  - 对 GET 请求遇到 ERR_ABORTED/ERR_EMPTY_RESPONSE/ECONNREFUSED 做 1 次指数退避重试。
  - 在 ScriptListPage 与 GeneratorsPage 的 loadData 中区分网络错误与业务错误并提示（参考 [api.ts](file:///Users/bytedance/Downloads/codeproject-main%202/frontend/src/services/api.ts)、[ScriptListPage.tsx](file:///Users/bytedance/Downloads/codeproject-main%202/frontend/src/pages/ScriptListPage.tsx)、[GeneratorsPage.tsx](file:///Users/bytedance/Downloads/codeproject-main%202/frontend/src/pages/GeneratorsPage.tsx)）。
- 在应用启动时增加后端健康检查（/api/health 代理至后端 /health），健康通过后再拉取脚本列表，避免首屏请求在后端未就绪时失败。

## 验证步骤
- 启动后端与前端，确认 /health 200。
- 访问 /api/scripts/?skip=0&limit=20 返回 200，脚本列表正常显示。
- 访问 /api/prompt-generators/model-types 与 /api/prompt-generators/ 列表返回 200。
- 执行章节创建与“为章节生成情节”，确认不再出现 500，前端链路成功。
- 验证 SSE 音频生成流程无代理中断。

## 影响与回滚
- 变更仅影响开发环境配置与后端初始化，不影响生产。
- 如需恢复至 8000 端口，可直接回改 Vite 代理并重启后端；WAL 配置可保留以提升并发。