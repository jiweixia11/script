## 目标
- 在分镜编辑页新增一个 Tab：首尾帧图片与生成视频
- 支持上传并保存分镜的首帧、尾帧图片，以及生成的视频文件
- 页面进入后若已有数据即直接展示（含已拼好的完整音频）

## 数据模型与存储
- 复用已有字段：Scene.start_frame_preview、Scene.end_frame_preview 作为首/尾帧图片 URL
- 新增字段：Scene.video_url（String），保存该分镜的视频 URL
- 物理存储：
  - 图片：app/static/images/scenes/<sceneId>/start.jpg|end.jpg（或保留原扩展名）
  - 视频：app/static/video/scenes/<sceneId>/main.mp4
- 访问路径：/static/images/... 与 /static/video/...（已在后端通过 StaticFiles 挂载）

## 后端接口
- POST /api/scenes/{scene_id}/media（multipart/form-data）
  - 字段：start_image、end_image、video（均可选）
  - 行为：保存文件到本地；更新 scene.start_frame_preview、scene.end_frame_preview、scene.video_url；返回更新后的 URLs
- GET /api/scenes/{scene_id}/media
  - 返回：{ start_frame_preview, end_frame_preview, video_url, narration_audio }
- 校验与约束：
  - 支持文件类型白名单（图片：jpg/png/webp；视频：mp4/mov）与大小限制
  - 创建目录时确保父级存在；文件名覆盖策略：重新上传则覆盖（可选加时间戳避免缓存）

## 前端改动
- SceneEditPage 新增 Tab：“首尾帧与视频”
  - 组件布局：
    - 左侧：首帧上传卡片（缩略图 + 上传按钮）
    - 右侧：尾帧上传卡片（缩略图 + 上传按钮）
    - 下方：视频上传与播放器（显示已上传的视频或占位）
    - 侧边：展示“已拼接完整音频（narration_audio）”的播放器
  - 交互细节：
    - 上传中显示进度与禁用按钮
    - 上传完成后更新 scene.* 字段并即时预览（加 ?t=timestamp 破缓存）
    - 首次加载时直接读取 scene 的 start_frame_preview / end_frame_preview / video_url 并渲染
- services/api.ts 新增：
  - scenes.uploadMedia(sceneId, formData)
  - scenes.getMedia(sceneId)

## 幂等与刷新体验
- 图片/视频落地到确定路径；重新上传覆盖同名文件，URL 不变，通过时间戳刷新缓存
- 进入页面渲染现有 URL；无需用户再次上传或生成
- 已拼接音频：若 scene.narration_audio 存在，底部播放器直接展示

## 验收
- 进入分镜页：若已有图片/视频/整段音频，则均直接展示
- 上传首帧/尾帧：文件写入到 app/static/images/scenes/{id}/，字段更新并可 200 访问
- 上传视频：文件写入到 app/static/video/scenes/{id}/，字段更新并可播放
- 刷新页面后所有资源仍在并可展示

## 兼容与安全
- 后端校验文件类型与大小，避免意外上传
- 前端在开发环境处理资源缓存与热更新引发的中止日志，不影响使用

如果确认，我将：
1) 添加 Scene.video_url 字段并实现后端上传/查询接口；
2) 在前端新增 Tab 与上传/展示组件；
3) 验证持久化与页面刷新展示的一致性。