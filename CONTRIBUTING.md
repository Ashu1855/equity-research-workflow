# 贡献指南 · Contributing

欢迎提交可复现的计算错误、证据定位问题和文档改进。请用虚构数据展示问题。提交前请确认你有权按本项目的 [Apache-2.0 许可证](LICENSE)提供改动。

## 复现和测试

在仓库根目录使用 Python 3.10 或以上版本。基本面、台账和筹码只依赖标准库。增长与估值另需 Node.js 20+，未安装时相关测试会跳过。检查公开范围时还需要 Git。

    python -X utf8 脚本/v7.py doctor
    python -X utf8 -m unittest discover -s tests -v
    python -X utf8 examples/demo/脚本/市场与竞争数据源.py
    python -X utf8 脚本/check_depth_spec.py examples/demo/深度分析.md --json

计算规则变动请附原表、单位、预期值及至少一个错误输入的测试。修改案例时同步复核[原始假设](examples/demo/案例资料.md)、主稿和清单。修改命令时更新两份 README。提交问题或 PR 时说明系统、Python 版本、最短复现步骤、预期与实际结果和已跑的测试。先清理日志中的路径、账号和数据。

## 公开前检查

1. 真实资料留在 private/，生成物留在 outputs/。逐项审阅新增公开文件，在 [.gitignore](.gitignore) 中按仓库相对路径逐个放行。不要使用目录通配符或强制添加。
2. 运行工作区检查。它比对 Git 跟踪文件、未忽略的新文件和逐项放行列表。若要移除文件，同步移除放行项并暂存删除。
3. 仅暂存已审阅的改动。运行暂存区检查，它读取 Git 索引中的文件内容和同一版本的放行列表。没有暂存快照的空仓库会报缺少 .gitignore。
4. 在本机检查暂存差异、作者和提交者邮箱。需要隐藏个人邮箱时，先在 GitHub 邮箱设置中取得自己的 noreply 地址，再为本仓库配置提交身份。不要把身份命令的输出贴到公开讨论中。
5. 首次公开已有历史的仓库时，另行审查可达提交、历史文件和作者信息。检查素材来源、引用和再使用权限。确认没有私人底稿、付费原文、内部服务配置、截图中的身份信息或授权链接。

    python -X utf8 脚本/check_public.py
    python -X utf8 脚本/check_public.py --index
    git diff --cached --check
    git diff --cached
    git var GIT_AUTHOR_IDENT
    git var GIT_COMMITTER_IDENT

检查返回 0 表示没有命中当前规则。非零时检查提示的文件、行号或 Git 状态。工具只检查当前选定快照，按规则提示常见凭据、带签名的链接、邮箱、本地路径和内网地址等。它无法判断资料授权，也不扫描历史。发现已公开的凭据时先撤销或轮换，避免在公开问题中粘贴原文。

## English quick guide

Use synthetic examples. Include OS, Python version, reproduction steps, expected and actual results, and test coverage. Update both READMEs for CLI changes. Before submitting, verify that you have permission to contribute under the [project license](LICENSE).

Install Node.js 20+ to include the optional model tests. Run the four commands above from the repository root. The [CI workflow](.github/workflows/ci.yml) runs on pushes, pull requests and manual dispatch, using Ubuntu and Windows with Python 3.10, 3.12 and 3.14. Its token has read access to repository contents. It does not publish artifacts.

Keep source material in private/ and generated files in outputs/. Review each new public path and add its exact entry to .gitignore. Run the public file check before staging, then use --index to inspect the staged snapshot. Review the staged diff and Git identities locally. Pattern checks cannot assess redistribution rights, detect every secret or inspect earlier commits. Never paste private reports, sensitive logs or live credentials into issues or pull requests.
