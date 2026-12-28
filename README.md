# 差旅报销助手 · Travel Reimbursement CN

把一趟出差的发票整理为**半张 A4 的中文报销单**。支持核对重复票据、分类汇总、按日计算津贴、人民币大写及每面两页的原票打印版。可以用支持 Agent Skills 的助手，也可以只用浏览器。只处理人民币单人单次行程。

![虚构数据填写的半页报销单](docs/preview.png)

**[下载技能 ZIP](https://github.com/Daniel822183/travel-reimbursement-cn/raw/refs/heads/main/portable/travel-reimbursement-cn.zip)**　·　[下载离线报销单](https://github.com/Daniel822183/travel-reimbursement-cn/raw/refs/heads/main/skills/travel-reimbursement-cn/assets/reimbursement.html)　·　[查看通用提示词](portable/通用提示词.txt)

## 从这里开始

| 使用环境 | 怎么做 |
|---|---|
| WorkBuddy | 在「专家·技能·连接器」的「技能」页，选择「添加技能 → 上传技能」，导入技能 ZIP。也可以选择解压后的技能文件夹。|
| 豆包工作 | 在「插件·技能」里选「添加 → 上传技能」，选择技能 ZIP。在「管理」中检查是否已导入。|
| 普通豆包或其他聊天助手 | 复制 [通用提示词](portable/通用提示词.txt)，附上获准提供的发票。把确认过的 JSON 复制到本地离线页。|
| 支持 Agent Skills 的开发工具 | 将 [travel-reimbursement-cn](skills/travel-reimbursement-cn/) 文件夹复制到该工具的技能目录，保持目录名不变。|
| 不使用 AI | 下载并用现代浏览器打开 [离线报销单](skills/travel-reimbursement-cn/assets/reimbursement.html)，点击「载入示例」试用。清空后手填，或点击「导入 JSON」。|

**安装哪个文件**　独立技能包名为 `travel-reimbursement-cn.zip`，打开压缩包即可见 `SKILL.md`。GitHub 的 Download ZIP 包含整个项目。只有源代码时，解压后进入 `skills/travel-reimbursement-cn`，选中里面的内容压缩，或在项目根目录运行 `python tools/package.py`。普通聊天助手没有技能入口时，走提示词与离线页的流程。

**首次使用**　导入后发一条指令，附上本次原始文件。把下面的日期、姓名和标准替换成实际信息。

> 给林小舟填差旅报销单。5 月 11 日至 13 日往返，年份为 2026，津贴每天 180 元。按票面含税金额归类。重复票据和行程外的票先列给我核对。生成半页表和 A4 发票附件，先不打印。

**只改标准**　保留原始明细 JSON 和发票，后续可直接说“把这个人的日标准改为 150 元，重算大小写，只出报销单”。脚本不会直接连接打印机。

## 一份样例的核算结果

[虚构样例](skills/travel-reimbursement-cn/assets/example.json) 包含往返交通、住宿、打车、燃油、餐饮等 6 张票。车船费 420 元、住宿 300 元、市内交通 56.80 元、燃油 120.35 元、餐饮 95.50 元，票款合计 992.65 元。3 天津贴为 540 元，合计 **1,532.65 元**。180 元只是该样例的标准。

网页自带示例，关闭前请点「下载 JSON」保存本地明细。导入时只粘贴从左花括号到右花括号的完整对象，去掉 Markdown 代码框。页面自身没有外部脚本、网络请求或自动保存。

## 脚本用法

Python 3.10 及以上。Windows 可将 python 替换为 py，macOS 或 Linux 可替换为 python3。以下命令均从项目根目录执行。建议在虚拟环境中安装可选依赖。

```sh
cd skills/travel-reimbursement-cn
python scripts/claim.py check assets/example.json
python -m pip install -r scripts/requirements.txt
python scripts/claim.py build assets/example.json --out ../../../demo-result
```

处理真实数据时，把 claim.json 和 receipts 目录放在项目之外。每张原票单独一个 PDF，文件可以有多页。每条明细的 file 字段填写相对 receipts 的文件名。以下路径相对于上一步的技能文件夹。

```sh
python scripts/claim.py scan "../../../receipts/去程.pdf" "../../../receipts/住宿.pdf"
python scripts/claim.py check ../../../claim.json
python scripts/claim.py build ../../../claim.json --out ../../../result --attachments ../../../receipts
```

| 文件 | 用途 |
|---|---|
| form.pdf | 报销单，A4 上半页，签字栏留空。只补打报销单时选它。 |
| packet.pdf | 仅指定附件目录时生成。第一页是报销单，后面每面两页原票，所有附页都保留。 |
| summary.json | 分类、天数、警告和大小写合计。修改时请用原始 claim.json。 |

打印 PDF 选择 A4 纵向、单面、每张 **1 页**。文件已经拼好。不要同时打印两个 PDF。网页打印时建议关闭浏览器页眉页脚。详见 [字段说明](skills/travel-reimbursement-cn/references/fields.md) 和 [运行说明](skills/travel-reimbursement-cn/references/run.md)。

## 准确性和隐私

- scan 提取文字版 PDF 的候选字段。多种票面排版、红冲、扫描件、缺失信息均需复核。脚本不提供税务验真或审批。核对购买方、人员、行程与单位制度后再使用。
- 住宿天数不按票数推断。开票日与实际出行日期分开。津贴采用本人确认的统一日标准，含出发和返回当日。日标准为零时填 0。没有报销依据的费用不要填入。
- 附件拼版只用于打印，保留原 PDF 备查。照片交给具有读图能力的助手核对，或手填。命令行拼版只接受 PDF。
- 本地脚本与离线表单不调用外部 AI。将原始文件上传给助手时仍受所用平台的数据处理方式影响。真实票据、明细及生成物应存放在项目之外。不要向公共仓库提交个人资料、发票号码或打印日志。
- 安装菜单、脚本执行权限和渲染效果取决于客户端。项目面向本地导入，未经过各家技能商店审核。若不允许运行 Python，使用提示词和离线页。

## 测试与分发

在项目根目录运行以下命令。PDF 测试需先安装可选依赖，网页计算测试需要 Node.js 18 或更高版本。

```sh
python -B -m unittest discover -s tests
node tests/test_page.js
python tools/package.py
```

打包工具只收录明列的项目文件，生成技能包、源码包和校验清单。发布到 GitHub 前检查打包内容与许可证。将源码包解压后的目录作为仓库根目录。发布版本时把独立技能 ZIP 添加到 Release。不要用真实发票作为公开测试数据。

本项目自有代码采用 [MIT](LICENSE) 许可。PDF 模式另行安装 [ReportLab](https://pypi.org/project/reportlab/) 和 [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html)。第三方依赖不随包分发，分别适用各自许可。PyMuPDF 提供 AGPL 和商业许可选项，部署或再分发前请自行核对适用条款。

参考 [Agent Skills 规范](https://agentskills.io/specification) · [WorkBuddy 本地导入](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market) · [豆包工作本地导入示例](https://docs.volcengine.com/docs/veknow/knowledge-compile-skill-product-usage-guide?lang=zh)
