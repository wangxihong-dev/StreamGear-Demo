# 第三方组件与模型

| 项目组成 | 随仓库保留的信息 |
| --- | --- |
| Python 后端 | [依赖清单](backend/requirements.txt)与[约束文件](backend/constraints.txt) |
| 前端 | [依赖声明](frontend/package.json)与[锁定文件](frontend/package-lock.json) |
| OCR 模型 | 检测 `PP-OCRv5_mobile_det`、识别 `PP-OCRv5_mobile_rec`、方向分类 `PP-LCNet_x1_0_textline_ori`，各模型目录含配置和参数。 |
| 演示图片 | 四张合成条码、主机和电源适配器示意图，以及包含演示内容的应用界面。 |

模型和依赖保留各自上游权利。当前资料能确认模型配置名称，原始权重的下载来源和单独再分发许可仍需发布者核对。项目源码的对外许可由作者选择。

## 模型文件校验

| 模型 | 本地权重 SHA-256 | 可核对的上游记录 |
| --- | --- | --- |
| PP-OCRv5_mobile_det | `afa1820cb16c1fd0dad589d0f8b389139061c1ef6d68019685fd07be997dda5b` | [模型页面](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_det) |
| PP-OCRv5_mobile_rec | `2460da90875937c94db97eba74ae3d9e5d4c4c57c42f1f41531c09a26bcc771a` | [模型页面](https://huggingface.co/PaddlePaddle/PP-OCRv5_mobile_rec) |
| PP-LCNet_x1_0_textline_ori | `0de2bcf996cf553e2b848dd7b1769dafffc6917b1ccdf55c1d8efe7909fbf743` | [模型页面](https://huggingface.co/PaddlePaddle/PP-LCNet_x1_0_textline_ori) |
