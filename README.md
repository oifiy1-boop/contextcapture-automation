# ContextCapture Automation

适用于 Windows x64 的 Codex Skill，面向 Bentley ContextCapture Center 10.19。通过本机 MasterKernel SDK 工作。项目独立开发，未附带 Bentley 软件、许可证、工程或照片。

## 安装

将 [contextcapture-automation](skills/contextcapture-automation) 整个文件夹复制到用户目录下的 `.codex/skills/`，在新会话中调用 `$contextcapture-automation`。已安装同名技能时先检查版本并备份。

影像目录检查和方格网挖填估算可使用现代 Python 3。工程读写需要已授权的 ContextCapture Center、对应的 64 位 Python 3.6 和随软件提供的 ccmasterkernel。按 Bentley 安装目录下 sdk 文档配置独立环境。旧版解释器仅用于可信本地数据。计算还需要运行中的 ContextCapture Engine 和匹配的任务队列。

## 使用

可直接说“检查指定航拍目录，创建新工程并报告空三准备情况，暂不提交计算”。[操作说明及命令](skills/contextcapture-automation/SKILL.md) 涵盖控制点 XML、任务监控、分块及 OSGB、OBJ、LAS、正射影像输出。挖填量工具只处理已配准的方格网 CSV。

## 验证范围

在 10.19.0.122 上用合成 JPEG 测试了许可检查、影像导入、工程保存重开、空三副本创建和状态查询。未完成真实航测数据的空三、控制点导入与生产导出验收。使用副本试算，并独立核验坐标、高程和精度。其他 SDK 版本未经验证。
