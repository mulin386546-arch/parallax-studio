# Parallax Studio 2.1 · 木林的 3D 视差演示设计师

将产品照片、三视图、拆解资料或 GLB 做成交互式网页版 PPT。支持逐页编辑和确认后放映。输出 HTML，非原生 PPTX。

## 获取技能

[下载完整 ZIP](https://github.com/mulin386546-arch/parallax-studio/archive/refs/heads/main.zip) · [查看技能入口](SKILL.md)

支持 Skills CLI 的环境可执行

```bash
npx skills add mulin386546-arch/parallax-studio --skill parallax-studio
```

若客户端未提供对应安装选项，可解压 ZIP，将含 SKILL.md 的文件夹改名为 parallax-studio，按客户端的本地技能导入方式加载。请先检查代码和权限。

## 复制给 AI 试用

> 请调用 parallax-studio，先用自带的 references/lamp.json 生成八幕台灯 HTML 审稿页，给我预览。

> 请调用 parallax-studio，用我上传的产品图和介绍制作一份 3D 视差网页演示。保持产品外观一致，先确认是否需要拆解，给我逐页可编辑的审稿预览，等我确认再生成放映版。

建议提供透明背景产品 PNG。单图使用分层视差，真实多角度旋转需要相应三维素材。效果依赖客户端工具、抠图能力和浏览器 WebGL 支持。

## 本地测试

在技能目录运行 Python 3

```bash
python3 -B scripts/build.py references/lamp.json lamp-demo.html
```

台灯为概念样例。内嵌 Three.js 的许可声明保留在渲染器中。
