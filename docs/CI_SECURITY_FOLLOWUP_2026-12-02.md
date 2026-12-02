# 2026-12-02 依赖安全复核（本地完成，未部署）

## 范围与基线

- 基线：`origin/main` / `7f9a136a06267ee4d0086e1ca2f357b721f44044`。
- 独立工作分支：`fix/security-refresh-20261202`。
- 只修依赖与锁文件，不改变功能、数据库迁移、Provider、Principal、Operation 或生产配置。
- 读取 GitHub Actions 扫描 `46761734505`（2026-12-01T22:37:45Z）的原始日志，并在本地使用校验 SHA-256 的 OSV-Scanner 2.4.0 重现。

## 纠正旧判断

不能仅凭连续扫描 failure 推断是 braces 例外到期。官方 GitHub Advisory API 返回 `GHSA-vfj7-8cjw-p6xm` 于 `2026-10-23T12:53:02Z` 撤回；当前基线扫描不再报告该公告。旧例外于 2026-11-08 到期，原样保留作为历史记录，不续期、不更新指纹，也没有增加忽略规则。

本次基线报告涉及 certifi、@vitest/mocker、cross-spawn、minimatch、Next.js、Vite；共 17 个不同公告标识（包含同一问题的 PYSEC/GHSA 别名，不等于 17 个独立漏洞）。不能把这些扫描结果直接等同于生产可利用性。

## 改动

| 依赖 | 基线 | 修复后 | 说明 |
| --- | --- | --- | --- |
| Next.js 及配套两个 ESLint 包 | 15.5.27 | 15.5.29 | 同一主版本补丁更新 |
| Vitest / mocker 链 | 4.1.11 | 4.1.12 | 同一主版本补丁更新 |
| Vite | 7.3.6 | 7.3.7 | 显式固定为 Web 开发依赖，确保 Vitest peer 真实解析至补丁版本，不依赖仅声明但未落实的 override |
| certifi | 基线扫描 2026.7.22 | 显式固定 2026.11.20 | 由 requirements.txt 统一约束开发与运行环境 |
| cross-spawn | 7.0.6 | 7.1.2 | 在父依赖允许范围内刷新锁文件 |
| typescript-estree | 8.65.0 | 8.74.0 | 同一主版本刷新传递依赖 |
| minimatch（estree 链） | 10.2.6 | 11.0.10 | 新版父依赖自身要求 ^11.0.1；未对旧 minimatch 3 链强制跨主版本覆盖 |

仅在现有依赖范围内刷新相关传递依赖；没有升级到 Next 16 或 Vitest 5。锁文件还包含刷新解析带来的元数据变化，生产原生依赖仍须经最终容器镜像门验证。

## 实际验证结果

在最终锁文件下重新执行：

- pnpm 10.13.1 frozen-lockfile 安装：退出 0。
- Web ESLint：退出 0。
- Web Vitest：41 个文件、142 项通过（单 worker）。
- Web Next.js standalone production build：退出 0，包含类型检查与构建追踪。
- API pytest：420 passed / 24 skipped / 14 warnings；跳过项不算通过，不声称数据库集成门完成。
- API Ruff、`uv pip check`：退出 0。
- 风险策略 12 项边界测试：通过。
- OSV-Scanner 2.4.0 对锁定源码依赖扫描：退出 0，当前数据库无告警；原漏洞门退出 0。
- 已知漏洞负向验证：隔离目录 `requests==2.19.1` 扫描退出 1，原漏洞门退出 1，明确拒绝未接受漏洞。
- `git diff --check`：通过。

本地原始证据另存于宿主机 `/home/ubuntu/.hermes/artifacts/vps-agent-security-20261202/`，含扫描 JSON、安装/测试/构建日志及机器可读验证结果；不将二进制或大日志提交仓库。

## 尚未完成

- 没有推送，GitHub CI 未执行本次补丁。
- 没有构建或验证最终 Docker 镜像、Caddy 集成及真实 PostgreSQL 环境门。
- 没有部署 M7.3 或通知防抖，没有升级任何运行中的 Go Agent。
- 生产实际版本、目标宿主机与访问权限仍须现场核对；历史部署记录不能代替实时镜像 revision。
- Go Agent 版本与整个 monorepo 发行版本不必一致，不能仅以 v0.4.0 对 v0.6.5 推断落后程度。

本记录证明本地依赖修复与列明验证通过，不表示生产已修复，也不保证不存在未知漏洞。
