## 问题定位与目标
- 浏览器报错 net::ERR_ABORTED，但后端静态文件存在且直连 200，属于前端加载过程中请求被中止（组件重挂载、Tab 切换、HMR、缓存）导致。 
- 目标：确保上传后的视频稳定可播放，避免被中途取消；失败时自动重载并回退到直链。

## 前端改造
### 新增稳定播放器组件
- 新建 StableVideo 组件（React）用于播放视频：
  - 初次加载使用 fetch(GET) 拉取文件 Blob → URL.createObjectURL → 设置到 <video src>，并用 AbortController 在卸载/切换时安全中止，避免浏览器主动 Abort。
  - 失败重试策略：
    - 第 1 次失败：为直链 src 追加时间戳 ?t=，再次尝试。
    - 第 2 次失败：退回直接使用直链 src（不经 fetch）。
  - 事件处理：onError 自动切换到时间戳版本；onLoadedData 标记成功，避免重复重试。
  - 组件使用 React.memo，内部引用 useRef 保持 objectURL 与状态，减少重渲染导致的 Abort。
- 文件：
  - frontend/src/components/StableVideo.tsx（新建）
  - Props：{ url: string; className?: string; preload?: 'none' | 'metadata' }

### 替换场景页的视频渲染
- 在 SceneEditPage.tsx 的“生成视频”区域将原生 <video> 替换为 StableVideo。
- 上传成功后：
  - setScene(...video_url) 更新。
  - 追加一次 sceneApi.getMedia(scene.id) 刷新，确保地址最新并触发播放器重载。
- 文件：
  - frontend/src/pages/SceneEditPage.tsx（替换视频标签与上传成功后的刷新逻辑）

### URL 构造与代理
- 保持 getAudioUrl 逻辑：开发环境 /static 直连 http://localhost:8000；生产环境走后端域名。
- 不修改 vite 代理（当前已指向 8000）。

## 后端验证（只读）
- 保持 FastAPI StaticFiles 提供静态视频；验证响应包含正确 Content-Type 与可 Range（Starlette 支持 Range）。
- 如仍遇到浏览器 Range 相关问题，准备后续方案：
  - 备用下载路由 /api/media/video/{scene_id} 使用 FileResponse 并设置 Cache-Control: no-store，供前端 fetch Blob 使用。

## 测试用例
- Playwright 端到端：
  1. 打开 /scripts/:scriptId/scenes/28 页面。
  2. 选择本地小视频上传，等待 toast “视频已上传”。
  3. 断言页面上 StableVideo 元素触发 loadeddata；同时网络请求 /static/video/scenes/28/main.mp4 返回 200。
  4. 人为切换 Tab 再返回，断言视频仍能播放（验证 Abort 防护）。

## 交付与验证步骤
- 实施上述代码改动。
- 本地启动前后端，打开预览页；在分镜 28 上传/播放，观察不再产生 ERR_ABORTED。 
- 提供代码修改文件清单与关键片段，确保后续可回滚。

请确认以上计划，我将开始实现并在本地完成上传与播放测试。