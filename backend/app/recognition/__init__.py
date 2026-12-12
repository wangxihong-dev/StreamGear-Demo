# -*- coding: utf-8 -*-
"""识别引擎包（纯计算，不依赖 FastAPI/DB）。

子模块：
- images：EXIF 校正、JPEG 归一化、缩略图、四方向；
- barcode：ZXing-C++ 原图扫描、预处理变体投票与完整条码框定位；
- decode：旧 pyzbar 兼容证据 + OpenCV 二维码解码；
- serial：条码下方序列号 ROI 与主机区域完整性质量检测；
- ocr：PaddleOCR 2.x/3.x 兼容封装；
- extract：编号正则、置信度分级、A/B 字段提取；
- pipeline：EXIF→解码→OCR→提取编排与统一 RecognitionPayload；
- engine：进程内单例 + 信号量 + 预热。
"""
