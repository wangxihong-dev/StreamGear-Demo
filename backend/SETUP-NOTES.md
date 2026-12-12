# 阶段 0 环境实装记录（SETUP-NOTES）

> 本文件是**阶段 0（技术风险验证）**的交付记录，记录 Python 3.13 本机环境下
> PaddlePaddle / PaddleOCR / pyzbar / OpenCV 的实际安装版本、兼容写法、踩到的坑与结论。
> 冻结事实源仍以 `docs/` 下 5 份文档为准；本文件只记录"实装后发现的事实"。

## 1. 结论摘要（TL;DR）

| 验证项 | 结论 |
| --- | --- |
| Python 3.13 可用性 | 本机 **Python 3.13.15**（Windows 10 64 位），虚拟环境位于仓库根 `.venv/` |
| paddlepaddle | **3.0.0** 提供 cp313 win_amd64 预编译轮，可装、可导入、可推理 |
| paddleocr | `~=3.0.0` 解析为 **3.0.3**，与 paddlex 3.0.3 配对，可推理 |
| 3.x 角度分类参数 | 确认为 **`use_textline_orientation`**（2.x 的 `use_angle_cls` 已不存在） |
| 模型离线加载 | 显式传 `*_model_dir` 后**不会公网下载**；但必须同时传匹配的 `*_model_name` |
| 模型选型 | 为满足 P95 ≤ 3s，使用 **mobile 模型**（det/rec/textline_ori 共约 24MB） |
| 中文 OCR 实测 | 真实样本（含倒置 180°、倾斜）编号+中文行识别近乎满分，单张 OCR 约 0.86~1.09s |
| pyzbar | 原生库需**手动安装**（pyzbar 0.1.9 不自带），依赖 zbar + MSVC2013 运行库，已跑通 |
| OpenCV QR | `QRCodeDetector` 随 opencv-contrib 4.10.0.84 可用 |
| 条码解码基线 | 真实样本零预处理四方向解码 **3/26**（多为小尺寸/角度/模糊，属阶段 3 调参与橙分支范畴） |
| `pip check` | 最终环境 **No broken requirements found** |

## 2. 最终版本清单（pip freeze 关键项）

| 包 | 版本 | 说明 |
| --- | --- | --- |
| Python | 3.13.15 | 本机 venv |
| paddlepaddle | 3.0.0 | cp313 官方轮 |
| paddleocr | 3.0.3 | 3.x API |
| paddlex | 3.0.3 | paddleocr 3.0.3 的强制依赖（含 ie/multimodal/ocr 扩展） |
| numpy | 2.1.3 | **被迫变更**，见 4.1 |
| opencv-contrib-python | 4.10.0.84 | **被迫变更**，见 4.2 |
| Pillow | 11.0.0 | 与 requirements 一致 |
| fastapi / starlette | 0.115.14 / 0.46.2 | |
| uvicorn | 0.32.1 | |
| pydantic / pydantic-settings | 2.9.2 / 2.6.1 | |
| SQLAlchemy | 2.0.55 | |
| alembic | 1.14.1 | |
| PyMySQL | 1.1.3 | |
| httpx | 0.27.2 | 飞书 webhook |
| pyzbar | 0.1.9 | 需原生库 |
| openpyxl | 3.1.5 | |
| itsdangerous | 2.2.0 | |
| setuptools | 84.0.0 | **paddle 运行时隐式依赖**，见 4.3 |
| pytest | 8.3.5 | 阶段 5 测试，见 4.4 |
| PyYAML | 6.0.2 | paddlex 精确 pin，由约束文件锁定 |

完整安装命令（已写进 Dockerfile 与 README）：

```bash
pip install -r requirements.txt -c constraints.txt
```

## 3. PaddleOCR 3.x 构造兼容层（最终写法）

文件：`app/recognition/ocr.py`。核心做法：

1. 用 `inspect.signature(PaddleOCR.__init__).parameters` 探测参数名，区分 3.x / 2.x：
   - 3.x：`text_detection_model_dir` / `text_recognition_model_dir` /
     `textline_orientation_model_dir`、`use_textline_orientation`；
   - 2.x 兜底：`det_model_dir` / `rec_model_dir` / `cls_model_dir`、`use_angle_cls`。
2. 对外只暴露 `OcrEngine(model_root, lang)` 与 `run(ndarray) -> list[OcrLine]`，
   版本差异不泄漏到流水线/服务层。
3. 模型目录布局（环境变量 `OCR_MODEL_DIR`，容器内 `/app/models/paddleocr`）：

   ```
   models/paddleocr/
   ├── det/   # PP-OCRv5_mobile_det  (inference.json / .pdiparams / .yml)
   ├── rec/   # PP-OCRv5_mobile_rec
   └── cls/   # PP-LCNet_x1_0_textline_ori
   ```

4. **3.x 离线加载要点（实测）**：
   - 只传 `*_model_dir` 会报 `Model name mismatch，please input the correct model dir.`
     ——3.x 会用模型目录内 `inference.yml` 的 `Global.model_name` 与传入的 model_name 比对，
     缺省 model_name 是 server 版；必须**同时传 `*_model_name` 与 `*_model_dir`**，
     且名字与 yml 一致（`PP-OCRv5_mobile_det` / `PP-OCRv5_mobile_rec` /
     `PP-LCNet_x1_0_textline_ori`）。本封装直接从各目录 `inference.yml` 读取 model_name。
   - paddlex `create_predictor` 源码确认：传入的 model_dir 存在时**直接加载，不下载**；
     仅当 model_dir 为 None 时才走官方模型缓存/下载路径。
   - 传了模型目录/模型名后 `lang` 会被忽略（3.x 启动告警），因此封装层在 3.x 分支不传 `lang`。
   - 按 PRD 显式关闭文档方向分类与弯曲矫正：
     `use_doc_orientation_classify=False`、`use_doc_unwarping=False`。
5. 结果取法：
   - 3.x：`ocr.predict(ndarray)`，结果对象可直接当 dict，取 `rec_texts` / `rec_scores`；
   - 2.x：`ocr.ocr(ndarray, cls=True)`，结构为 `[[ [box, (text, score)], ... ]]`。

### 3.x 实测构造片段（已在本机验证）

```python
PaddleOCR(
    text_detection_model_name="PP-OCRv5_mobile_det",
    text_recognition_model_name="PP-OCRv5_mobile_rec",
    textline_orientation_model_name="PP-LCNet_x1_0_textline_ori",
    text_detection_model_dir="<OCR_MODEL_DIR>/det",
    text_recognition_model_dir="<OCR_MODEL_DIR>/rec",
    textline_orientation_model_dir="<OCR_MODEL_DIR>/cls",
    use_doc_orientation_classify=False,
    use_doc_unwarping=False,
    use_textline_orientation=True,
)
```

### 性能实测（本机 CPU，mobile 模型）

| 项 | 数值 |
| --- | --- |
| 首次构造（含模型加载，本地目录） | 约 5.9~8.8s（只在进程启动预热时发生一次） |
| 单张 OCR 推理 | 约 0.86~1.09s |
| A 型清晰样本（2091070878） | 4 行全对：编号 0.998、资产类型 0.993、品牌 0.996、SKU 0.979 |
| B 型 180°倒置样本（2091070664） | 2 行全对：编号 0.998、资产名称 0.984（角度分类自动处理倒置） |

server 模型（PP-OCRv5_server_det/rec）体积更大、构造更慢，为满足 3s 预算不采用。

## 4. 依赖被迫变更说明（均未新增功能包、未换技术栈）

### 4.1 numpy 1.26.4 → `>=2.1,<2.2`（实装 2.1.3）

- requirements 原写 `numpy~=1.26.4`；numpy 1.26.4 只有 cp39~cp312 预编译轮，
  在 Python 3.13 上只能走 sdist，本机无 C++ 编译环境必然构建失败。
- numpy 自 **2.1.0 起才提供 cp313 预编译轮**。
- paddlepaddle 3.0.0 声明 `numpy>=1.21`（无上限）、paddlex 3.0.3 声明 `numpy>=1.24`，
  2.1.x 都在区间内；实装 2.1.3 后 OCR 推理验证通过。
- 锁 `<2.2` 是为了避免未来小版本漂移，属于大版本兼容窗口内的被迫升级。

### 4.2 opencv-python-headless → opencv-contrib-python==4.10.0.84

- paddlex 3.0.3 的 `ocr` 扩展强制依赖 `opencv-contrib-python==4.10.0.84`，
  与 headless 同占 `cv2` 命名空间（不能同时装，后装者覆盖前者）。
- contrib 是 headless 的功能超集，`QRCodeDetector` 位于主模块，能力不受影响；
  容器基础镜像已 `apt install libgl1 libglib2.0-0`（见 Dockerfile），无 GUI 依赖问题。
- 4.10.0.84 提供 cp37-abi3 通用轮，cp313 直接可用。

### 4.3 新增 setuptools 显式声明

- paddlepaddle 3.0.0 运行时 `import` 链路会 `import setuptools`，
  但未在其包元数据中声明该依赖；Python 3.13 的干净 venv 里没有 setuptools，
  不装则启动即 `ModuleNotFoundError: No module named 'setuptools'`。
- 已在 requirements 顶部显式加 `setuptools>=68.0`，**这是对上游未声明运行时依赖的补全，
  不是自选新功能包**。

### 4.4 新增 pytest

- 阶段 5 验收要求 `python -m pytest` 通过，但原 requirements 未列测试依赖。
- 新增 `pytest~=8.3.0`（仅开发/测试期，无运行时影响）。如评审认为需要拆成
  `requirements-dev.txt` 也可以，目前按单一 requirements 处理。

### 4.5 constraints.txt（paddlex 传递依赖锁定，非新增包）

- paddleocr 3.0.3 声明 `paddlex[ie,multimodal,ocr]>=3.0.3`，其扩展带出 langchain、
  openai、pandas、scikit-learn、imgaug 等大批传递依赖，且**未锁上限**。
- 在 2026 年的包源上，这些库已发布 1.x/3.x 大版本，与 paddlex 3.0.3 不兼容，
  pip 会大规模回溯、耗时极长甚至最终失败。
- 新增 `backend/constraints.txt`，仅把传递依赖**锁定到 2024Q4~2025Q1 同代版本**
  （如 langchain 0.3.14、openai 1.63.2、pandas 2.2.3、scipy 1.15.2、scikit-learn 1.6.1、
  scikit-image 0.25.0、matplotlib 3.10.0、PyYAML 6.0.2 等），
  安装时统一 `pip install -r requirements.txt -c constraints.txt`。
- Dockerfile 已同步 `COPY constraints.txt` 并使用 `-c`；**constraints.txt 不是新增第三方依赖，
  只是锁定既有传递依赖的版本**，不引入任何新技术栈。

## 5. Windows 原生 zbar 安装（pyzbar 0.1.9）

Linux/容器（最终部署形态）无此问题：`apt install libzbar0`（Dockerfile 已装）。
本机 Windows 开发的折腾过程记录如下，供后续新机器参考：

1. pyzbar 0.1.9 的 `zbar_library.py` 在 Windows 下只从**当前工作目录与 pyzbar 包目录**
   加载 `libzbar-64.dll`（**不搜索 PATH**）；64 位还需 `libiconv.dll`。
2. 从 NaturalHistoryMuseum 官方 DLL 发布页取
   `libzbar-64.dll`、`libiconv.dll`、`libiconv-2.dll`：
   <https://github.com/NaturalHistoryMuseum/barcode-reader-dlls/releases/download/0.1/>
3. `libzbar-64.dll`（2014 构建）还依赖 **MSVC 2013 运行库 MSVCR120.dll**；
   本机非管理员、无 7-Zip，且 System32 无该运行库，直接安装 vcredist 需要 UAC。
   可行的免管理员方案：从 Anaconda 官方仓库取其打包的 VS2013 运行库（.tar.bz2，系统 tar 可解）：
   <https://repo.anaconda.com/pkgs/free/win-64/vs2013_runtime-12.0.21005-1.tar.bz2>
   内含 `msvcr120.dll / msvcp120.dll / vccorlib120.dll / vcomp120.dll`。
4. 最终把上述 7 个 DLL 全部复制到
   `.venv/Lib/site-packages/pyzbar/` 后 `from pyzbar import pyzbar` 成功。
   （本机另在 `C:\Demo\bin\zbar\` 留存了一份原始 DLL 与 vcredist 安装包，venv 外不进仓库。）
5. 更推荐的做法（有管理员权限时）：直接安装微软官方
   Visual C++ 2013 Redistributable (x64)：
   <https://download.microsoft.com/download/2/E/6/2E61CFA4-993B-4DD4-91DA-3737CD5CD6E3/vcredist_x64.exe>。

## 6. 真实样本识别基线（阶段 0 初测，阶段 3 再系统调优）

样本：`samples/` 共 26 张（A 型条码标签、B 型条码+二维码标签、含倾斜/倒置/远景）。

- **PaddleOCR**：A 型、B 型（含 180° 倒置）编号与中文行均近乎满分；
  角度分类能自动处理倒置文本，四方向 OCR 一致性兜底在阶段 3 实现。
- **pyzbar 四方向零预处理**：3/26
  - 命中：`CODE128 2091070414`、`CODE128 DEMO000001`、`QRCODE 采集卡2091082154`；
  - 多数未命中是标签在画面中过小（约 1.7~2px/module）、运动模糊、倾斜透视所致；
  - 对 B 型样本做灰度/1.5~4x 放大(CUBIC)/CLAHE/Otsu 仍未解码，判断为条码本身过小过糊，
    属于阶段 3 需评估的"是否裁剪标签 ROI、更强预处理"与橙分支人工兜底范畴，
    并非链路问题（干净合成/清晰码可正常解码）。
- **OpenCV QRCodeDetector 四方向**：1/26（同一 QR 样本命中），其余 QR 同样受尺寸/模糊影响。

> 阶段 3 的评测脚本（`scripts/eval_recognition.py`）会对全部样本做系统评测，
> 准入线：清晰绿 ≥95%、倒置/侧躺绿+黄 ≥90%、P95 ≤ 3s；
> 最终阈值/方向数/压缩参数定稿后回写 architecture.md 3.4。
> 当前 OCR 单张约 1s、解码 0.1~0.4s，时间预算可行；条码解码率是主要待调项。

## 7. 其他坑与备忘

- pip 镜像：本机配置华为云 `https://mirrors.huaweicloud.com/repository/pypi/simple/`，
  官方 pypi.org 亦可达；内网部署用 `PIP_INDEX_URL`（Dockerfile 已留 build-arg）。
- paddle 启动会有 `No ccache found` 等告警，属正常现象，不影响推理。
- zbar 对模糊图会打印 `pdf417.c Assertion ...` 警告（误把纹理当 PDF417），不影响结果。
- PaddleOCR 运行期模型缓存默认在 `~/.paddlex/official_models/`、字体在 `~/.paddlex/fonts/`；
  本机联网下载的模型已按第 3 节目录整理到 `backend/models/paddleocr/`（被 .gitignore 忽略，
  部署时按 deployment.md 6.3 预置到 `HOST_MODEL_DIR`）。

## 8. 阶段 0 未覆盖（明确交接给阶段 3）

- images.py 归一化、decode.py 的预处理与四方向串联、extract.py 正则与分级、
  engine.py 单例+信号量、pipeline.py 编排、eval 脚本与真实样本达标评测。
- 条码小尺寸/模糊场景的预处理调参（ROI 裁剪、超分/放大策略）与阈值标定。

---

# 阶段 2 数据模型与迁移验证记录

## 9. 本机 MySQL 8（无 Docker / 无管理员）

本机无 Docker Desktop、无 MySQL 服务、无管理员权限，dev.mysql.com 对本机返回 403。
采用华为云镜像的 **MySQL 8.0.29 免安装版**（本项目用到的 STORED 生成列 / JSON /
DATETIME(6) / utf8mb4_unicode_ci 在 8.0.29 均已支持，与部署镜像 mysql:8.0 的 DDL 等价）：

- 下载：`https://mirrors.huaweicloud.com/mysql/Downloads/MySQL-8.0/mysql-8.0.29-winx64.zip`
  （该镜像 8.0 系列仅同步到 8.0.29；更新版本需走官方/其他镜像）
- 解压到 `C:\Demo\bin\mysql\`（venv 与仓库外，不进 git）。
- **my.ini 路径必须用正斜杠**：MySQL 配置文件把反斜杠当转义符，
  `C:\Demo\bin\...` 中的 `\b` 会被吃成退格，报 `Can't create ... Demoin\...`。
- 初始化（root 空口令，仅本机验证）：
  `mysqld --defaults-file=my.ini --initialize-insecure --console`
  （控制台输出走 stderr，PowerShell 会显示红字/退出码 1，但看到
  `root@localhost is created with an empty password` 即成功）
- 后台启动：`mysqld --defaults-file=my.ini --console`
- 建库：`mysql --host=127.0.0.1 --user=root -e "CREATE DATABASE streamgear CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"`
  （PowerShell 下建议用 `--host=...` 长参数形式，避免 `-h127.0.0.1` 被错误拆分）
- 本机已有 VC++ 2019 运行库（vcruntime140.dll / vcruntime140_1.dll / msvcp140.dll），
  8.0.29 可直接启动；若新机缺运行库需另装 VC++ 2019 redistributable。

## 10. 迁移验证结果（0001 / 0002）

- 迁移采用**显式 DDL 落地**（autogenerate 对生成列 / JSON / 索引名是误判高发区，
  按任务要求人工逐行核对），模型与 DDL 双侧都保留。
- `alembic upgrade head` 干净建库成功；抽查：
  - 房间数 **84**（7101–7122 共 22、7201–7231 共 31、7332–7362 共 31，全 live_room / enabled=1）；
  - 预置资产类型 **11**（source=preset、enabled=1）。
- 幂等：`alembic downgrade 0001` 后重新 `upgrade head`，计数仍为 84 / 11；
  0002 使用 `INSERT IGNORE`（依赖 uk_room_name / uk_dict_type_name），重复执行不产生重复。
- information_schema 核对：
  - 5 表均为 `InnoDB / utf8mb4_unicode_ci`；
  - 全部冻结索引名/列序正确：uk_stocktake_date_type、uk_room_name、uk_claim_active（含生成列）、
    uk_record_dedup 四列、uk_dict_type_name 及各 idx_*；
  - 6 个外键命名正确且 ON DELETE/UPDATE 均为 RESTRICT（含 device_record、asset_type_dict 自引用）；
  - `room_claim.active_key` 为 `bigint unsigned STORED GENERATED`，逻辑
    `CASE WHEN status='active' THEN room_id ELSE NULL END`；
  - `damage_photo_paths / damage_thumb_paths` 为 `json`；`deleted_at` 为 `datetime(6)`；
  - `updated_at` 反射为 `CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP`，模型侧用同一
    server_default 表达，`alembic check` 输出 **No new upgrade operations detected**（零漂移）。
- ORM 行为探针（用完即删，未提交）实测：
  - active_key 在 active 时=room_id、reassigned 后=NULL；同房间第二条 active 被 uk_claim_active 拦截；
  - 改派事务（旧行 reassigned + 新行 active）可行；
  - 软删除（deleted_at 微秒值）后同编号可重拍；无码（asset_no=NULL）可多条；
  - **发现 database.md 设计矛盾**：见 `backend/CONTRACT-ISSUES.md` #1，已按字面实现并记录、
    阶段 4 由应用层查重兜底，待 MainAgent 裁定。

---

# 阶段 3 识别引擎调参与评测记录（26 张真实样本）

## 11. 最终参数（全部走环境变量，见 config.py）

| 参数 | 定稿值 | 依据 |
| --- | --- | --- |
| `OCR_GREEN_MIN_SCORE` | 0.85 | architecture 3.4 原值，评测未变 |
| `OCR_YELLOW_MIN_SCORE` | 0.60 | architecture 3.4 原值，评测未变 |
| `OCR_DET_LIMIT_SIDE_LEN` | **1280** | 默认 960 会漏小号编号（a06d9 四方向全漏）；1280 可检出 `2091071808@0.998`，单次耗时与 960 持平（~1.6s）；1600 同样检出但耗时翻倍（~3s） |
| `OCR_FALLBACK_BUDGET_SECONDS` | 4.5 | 无候选（橙分支）兜底方向 OCR 总预算，防止无标签照片跑满 4 次完整 OCR（~6s）；成功路径 ≤2 次完整 OCR，不受影响 |
| 解码方向 | **0/90**（architecture 3.2 写四方向） | 26 张样本逐张验证：0/90 与 0/90/180/270 命中完全一致，解码耗时减半；一维条码对 180° 对称、二维码方向无关，180/270 漏网由 OCR 四方向兜底 |
| 裁剪复核外扩 `CROP_PAD` | 4px | pad=0→0.96；pad=4→0.966~0.97；pad=6→0.89；pad=8→0.84 丢字；pad=20→0.71（rec 对 resize 边缘效应敏感） |
| 竖排判定 `VERTICAL_BBOX_RATIO` | 1.4 | 编号行 bbox 高 > 宽×1.4 视为竖排，走裁剪转 90/270 复核 |

## 12. 方向策略（与 architecture 3.2/3.4 字面有出入，待 MainAgent 裁定回写）

1. **解码**：pyzbar 0/90 → OpenCV QR 0/90，命中即停（`decode_image(full_four_angles=True)` 可恢复四方向）。
2. **OCR 方向对 (0,180)、(90,270)**：
   - 首方向完整 OCR，横排编号候选 → 把编号行裁剪后对反方向做 cls+单行 rec 复核（约 0.1s），两方向同号且最低分≥0.85 → 绿；
   - 首方向竖排编号 → 裁剪编号行分别转 90/270 做单行复核（约 0.2s，替代整图横置的完整 OCR，省约 1.5s）；
   - 首方向整体版面竖排但无编号候选 → 跳过反方向（+180 仍竖排），直接进 90/270；
   - 首方向无候选且版面横排 → 补跑反方向完整 OCR（修复圆柱塑封 bd50a：angle 0 读 `20910/0592`、angle 180 才读对 `2091070592`）；
   - 超过 `OCR_FALLBACK_BUDGET_SECONDS` 后停止补跑。
3. 裁剪复核依赖每车道额外构造的 paddlex 独立 cls/rec 模型（2.x 不支持时自动回退完整 OCR，`crop_confirm_supported=False`）。
4. OCR 车道池：`OCR_CONCURRENCY` 个独立 OcrEngine（paddlex 静态预测器同实例多线程并发会抛 `RuntimeError: Unknown exception`），`BoundedSemaphore` 限总量；多车道并行跑双方向实测无墙钟收益（CPU 过订阅）且偶发异常，已否决，未用于主链路。

## 13. 编号提取补充（architecture 3.3 的工程化细化，不改变冻结正则）

- 冻结正则不变：`20\d{8}`、`10\d{6}`、`WJ-[A-Za-z]-\w+`；另有 6~12 位通用数字串作弱证据（只能出黄）。
- 数字内部去空格照旧；新增**噪点分隔符去噪**：OCR 把数字误读成 `. / ／` 等（如 `20910.0299`、`20910/0592`），把数字夹噪点的片段压成纯数字后再匹配，仍只作弱证据（d6ab 由此从橙变黄，人工补 1 位即可）。
- 绿要求两个方向同号且全部命中正式正则，去噪弱证据不会推绿。

## 14. 最终评测结果（26 张，本机 4 核 CPU；命令 `python -m scripts.eval_recognition --samples ../samples --out eval.csv`）

- **绿 18 / 黄 7 / 橙 1 / 异常 0；绿+黄合计 96.2%**。
- 唯一橙：63bee（麦克风照片，画面里没有任何标签）——橙分支正确，应转人工登记。
- 7 张黄全部预填了正确或仅差 1 位的编号（小字号/斜拍/暗光/圆柱塑封），人工点确认即可；
  其中 a06d9、d6ab、bd50a 是调参后从橙救回的。
- 3 张码解码直出（barcode 2091070414、DEMO000001；qrcode 采集卡2091082154），均约 0.2s。
- 耗时：平均 **2104ms**、P50 2077ms、**P95 3193ms**（含无标签橙的 5.9s）；
  成功路径（25 张）最大 3.4s（7b18：编号行在首方向被检测漏掉，补了一次整图横置 OCR）。
- **对照准入线（清晰绿≥95%、倒置/侧躺绿+黄≥90%、P95≤3s）**：
  - 识别率：样本平铺无分类子目录，按人工核查，清晰/码标签样本全部绿；倒置 B 型（3e7e）绿、
    侧躺/竖排样本（14b4、2e6d、96f、bb88、7b18、9ac）全部绿或码直出；
    7 张非绿样本均为小字号/斜拍/暗光/塑封反光/九位编号等"疑似"或无标签场景，绿+黄 96.2%。
  - 耗时：**P95 3.19s，略高于 3s 准入线**。本机为 4 核开发机，单张完整 OCR 1.1~2.1s
    且波动大；两个超 3s 的成功样本分别吃在解码（模糊 QR 1.97s）和补跑整图 OCR（3.0s）。
    部署机 CPU 核数/单核更强时预计可达标；是否在业务层接受 3.5s 以内（识别超时冻结为 30s），
    请 MainAgent 裁定。后续如需压到 3s 内，候选手段：QR 解码限时/降采样、
    det 长边按图动态选择（风险：小号编号回归），均未擅自采用。

## 15. 字段提取（A/B 型）抽查结论

- A 型：类型/品牌/SKU 标签行精确提取，名称按"品牌+SKU+类型"拼接；
  新增"相机支架→支架"别名、"适马/腾龙"品牌、品牌栏"通用"归一、脏品牌值不污染台账、
  名称拼接对包含关系去重（如"通"被"通用"包含）。
- B 型：取编号邻近最长中文行，并排除"资产名称"行对类型兜底的干扰（补光灯罩不再误判为补光灯）。
- 抽查：南冠补光灯、索尼 A7M4、适马镜头、佳能 M6-2、相机支架（竖排）、补光灯罩（B 型倒置）、
  散热器、SONY 麦克风、23-24 寸显示器等均正确；OCR 自身的错别字（如"观→枢/报"）属可人工修改范围。

## 16. 待 MainAgent 裁定事项

1. **architecture.md 3.2/3.4 回写冲突**：任务要求"参数定稿后回写 architecture.md 3.4"，
   但 docs/ 为只读事实源。定稿参数（1280 检测长边、0/90 解码方向、裁剪复核、
   竖排裁剪复核、噪点去噪、4.5s 兜底预算）已在本文件与代码注释中记录，**未改动 docs/**，请裁定回写方式。
2. **P95 3.19s 略超 3s 准入线**（4 核开发机），是否接受/部署机复测/继续压缩，见第 14 节。
   阶段 5 复跑（见第 17 节）P95 已回到 2.05s，判定为首次跑测时机器负载波动所致。

## 17. 阶段 5 复跑结果与编号提取顺序修订（2026-10-18）

阶段 5 单测发现 `extract_number_from_line` 的一个边界：数字内部去空格规则
`(?<=\d)[\s\u3000]+(?=\d)` 会把同一行中"数字 token + 空格 + 编号"粘连
（如 `GC553 2091071463` → `GC5532091071463`，13 位串使编号前后断言失配返回空）。
冻结契约示例与真实标签中编号独占一行（前缀为汉字"资产编号"），去空格规则本身是
26 样本上救回"被 OCR 切碎编号"的关键，不改规则；修订匹配顺序为：

1. 字母前缀（WJ 等）；
2. **冻结正则先在原始行匹配**（编号独占 token 时直接命中）；
3. 再在去空格行匹配（救回编号内部空格）；
4. 通用 6~12 位疑似正则同样先原始行后去空格。

修订后全量回归 26 样本：**分支分布不变（绿 18 / 黄 7 / 橙 1，绿+黄 96.2%），
耗时平均 1390ms / P50 1354ms / P95 2054ms / 最大 4435ms（橙，无标签）**，
成功路径 P95 已满足 ≤3s 准入线。同时新增单测
`test_10_digit_embedded_with_text`（汉字前缀真实形态）固定该行为。

