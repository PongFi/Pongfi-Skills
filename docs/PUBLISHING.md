# 发新版前的清单

1. 新技能的文件夹里有 `SKILL.md`、`README.md`、`tests/`，头部写了 `license`。
2. 两份首页（`README.md`、`README.en.md`）的表格加上它，技能总数改对。
3. `CHANGELOG.md` 写明变化，`CITATION.cff` 的版本号和日期跟着改。
4. 跑检查和测试，都通过：

```bash
python3 scripts/check_repo.py
```

5. 推送后等 GitHub 上的自动测试变绿，再建 Release。

`scripts/publish_to_github.sh` 是 2026 年 8 月第一次建仓库时用的，以后更新不用它。
