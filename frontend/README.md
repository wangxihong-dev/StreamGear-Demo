# StreamGear 直播间设备清点系统 · 前端

界面按钮、误拍删除和手机导出步骤见[图解盘点指南](../README.md#用手机盘点)。

单 Vite 工程提供两个入口

- **H5（手机端，Vant）**：`base=/h5/`，现场人员拍标签、登记无码设备、保存主机高清照，提交房间后可下载带图片的 Excel；
- **PC 后台（Element Plus）**：`base=/admin/`，队长看进度看板、改派、待补录、房间/字典管理、导出。

技术栈：Vue 3 + Vite + TypeScript + Pinia + Vue Router + Vant / Element Plus（均按需引入）+ axios + compressorjs。

> 接口对接以 `docs/api-contract.md` 为唯一事实源。前端内置手写 mock，用环境变量 `VITE_USE_MOCK` 一键切换，业务代码里没有 mock 分支。

## 一、环境要求

- Node.js 建议 20 及以上（开发机实测 node v22 / npm 10）。
- 依赖全部锁定在 `package.json`，**不要新增依赖**。

## 二、安装（含内网 npm 源）

```powershell
cd frontend

# 内网环境：先切换到公司内网 npm 源
npm config set registry https://registry.npmjs.org/
# 公网/镜像环境可用：
# npm config set registry https://registry.npmmirror.com

npm install
```

## 三、开发（dev）

```powershell
npm run dev
```

- dev server 端口 **5173**（`host:true`，同时监听局域网地址）。
- 单 dev server 同时承载两套入口：
  - H5：<http://localhost:5173/h5/>
  - PC 后台：<http://localhost:5173/admin/>
- `server.proxy` 把 `/api`、`/uploads` 代理到本地后端 `http://127.0.0.1:8000`（需先启动后端）。
- dev 下用 `vite.config.ts` 的多应用中间件把 `/h5/xxx`、`/admin/xxx` 的 history 路由回退到各自入口 HTML。

### 真机调试（手机 / 微信内置浏览器）

手机与电脑连**同一内网 WiFi**，手机浏览器访问：

- 系统浏览器：`http://<电脑内网IP>:5173/h5/`
- 微信内：把上面的地址发到微信里打开，测试相机 / 相册 / 压缩 / 复制（对应 architecture 13.2 第 16 条）。

启动后终端会打印 `Network: http://192.168.x.x:5173/`，直接用该 IP。

真机重点验证清单：

1. **拍照**入口（`capture="environment"`）能拉起后置相机；
2. **相册**入口独立可见、可从相册选图（不能被 capture 隐藏）；
3. 选图后 compressorjs 本地压缩生效（quality≈0.8、maxWidth=1600、image/jpeg）；
4. 手机竖拍 / 横拍 / 倒置照片方向正确（EXIF orientation，compressorjs 会读取 EXIF）；
5. 识别中遮罩、失败卡片重试、无白屏；
6. 群消息文案"复制文本"在微信内可用（已做 `navigator.clipboard` → `execCommand` 回退）。

> 微信内置浏览器对 Vite 模块有强缓存，真机调试若发现代码没更新，强制刷新或清缓存（电脑端用自动化时需 CDP `Network.clearBrowserCache` + 忽略缓存刷新）。

## 四、mock 开关

`.env.development`：

```ini
VITE_USE_MOCK=true   # 开发默认 true：纯前端跑通全流程，不需要后端
VITE_API_BASE=       # 留空走 dev 代理
```

`.env.production`：

```ini
VITE_USE_MOCK=false  # 联调/上线：走真实后端（nginx 同源 /api、/uploads）
```

- 切换方式：把 `VITE_USE_MOCK` 改为 `false` 后**重启** `npm run dev`；或在命令前覆盖：

  ```powershell
  $env:VITE_USE_MOCK="false"; npm run dev
  ```

- mock 数据在 `src/mock/`（`db.ts` 种子 + `server.ts` 手写路由，只用 Promise + setTimeout，无 mock 库），响应结构严格照抄 `api-contract.md` 的 DTO 与示例，覆盖绿/黄/橙/灰、409、cross_room、cross_batch、4091/4092/4093、5030/5040 等分支。

mock 下的便捷调试开关（浏览器 console，刷新后生效）：

| 作用 | 语句 |
|---|---|
| 预置身份（免中文输入） | `localStorage.setItem('streamgear_identity', JSON.stringify({role:'tech',name:'张三'}))` |
| 识别分支 | `localStorage.setItem('streamgear_mock_branch','green' \| 'yellow' \| 'orange' \| 'timeout' \| 'warmup')` |
| 模拟飞书失败 | `localStorage.setItem('streamgear_mock_feishu_fail','<room_id,逗号分隔>')`，测完 `removeItem` |
| 后台口令 | `admin` |

> 全页刷新会把内存 mock 重置回种子；SPA 内导航保留。

## 五、构建（build）

```powershell
npm run build        # 先 vue-tsc 类型检查，再分别构建 H5 与 PC
```

等价于：

```powershell
npm run type-check   # vue-tsc --noEmit，必须零错误
npm run build:h5     # vite build            -> dist/h5（base /h5/）
npm run build:admin  # vite build --mode admin -> dist/admin（base /admin/）
```

产物：

```
dist/
├── h5/
│   ├── index.html
│   └── assets/
└── admin/
    ├── index.html
    └── assets/
```

与 `deploy/nginx.conf` 对齐：`/h5/`、`/admin/` 各自 `try_files ... /h5/index.html`、`/admin/index.html`；`deploy/Dockerfile.nginx` 把 `dist` 拷到镜像 `/usr/share/nginx/html`。

只做类型检查（更快）：

```powershell
npm run type-check
```

## 六、目录结构（要点）

```
src/
├── main-h5.ts / AppH5.vue      # H5 入口与根组件
├── main-admin.ts / AppAdmin.vue# PC 后台入口（注册 4010 跳登录、4230 只读）
├── router/                     # h5.ts、admin.ts 两套路由（懒加载）
├── stores/                     # identity、currentBatch、roomContext、adminAuth
├── api/                        # 按业务模块封装的请求（http.ts 统一解包/错误码）
│   ├── http.ts                 # axios 实例（withCredentials、上传 35s）、ApiError
│   ├── recognition/records/... # 各业务接口
│   └── dashboard/rooms/.../admin/exports.ts
├── components/
│   ├── h5/                     # 拍照、四分支、无码、损坏、编辑等
│   └── admin/                  # RecordEditDialog 等
├── views/
│   ├── h5/                     # 欢迎、首页、颜色认领、店长选房、清点、消息预览
│   └── admin/                  # Login/Layout/Dashboard/Batches/Recheck/Records/Rooms/Dict/Exports
├── mock/                       # 手写 mock（db.ts 种子、server.ts 路由）
├── utils/                      # compress、clipboard、download、format
└── styles/
```

## 七、关键实现约定（与 PRD / 架构对齐）

- 照片压缩：compressorjs，`quality≈0.8`、`maxWidth=1600`、`mimeType=image/jpeg`，手机本地压缩后再上传；compressorjs 失败回退原图。
- H5 拍照与相册是**两个独立入口**：相机 `accept="image/*" capture="environment"`，相册 `accept="image/*"`（无 capture）。
- 橙分支重拍计数 `retry_count` 纯前端本地状态，不建记录；第 3 次失败后才开放"手动输入 / 无码登记"。
- 不做离线队列、不做失败自动补传；上传失败保留照片 + 重试按钮，全程有"识别中/上传中"状态。
- 上传请求超时 35s；统一信封 `{code,message,data}` 解包；导出为 blob、飞书为逐条结果。
- H5 无登录态：身份/姓名存 localStorage（Pinia identity store），随写接口带 `photographer_role/photographer_name`、`claimer_name`；PC 后台靠 HttpOnly cookie（axios 默认 `withCredentials`）。
- 错误码统一处理：4011 口令错（登录页）、4010 跳后台登录、4001 待确认弹窗、4090 硬拦截、4091 冲突刷新、4092/4093 房间相关、4230 全局只读、5030 可重试、5040/5xx 失败卡片。

## 八、联调与自查

- 联调真实后端：`VITE_USE_MOCK=false` 后按 `docs/PRD.md` 第 15 章 AT-01~AT-76 逐条核对。
- 前端 / 端到端自查表见 `docs/AT-自查表.md`（本仓库 frontend 目录下）。
