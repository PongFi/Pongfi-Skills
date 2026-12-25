# 参与说明

谢谢你愿意帮忙。

## 报问题、提想法

到 [Issues](https://github.com/PongFi/Pongfi-Skills/issues/new/choose) 选一个模板填。贴材料之前，先把名字、电话、账号、合同编号这类信息删掉。

## 改代码或文字

1. Fork 本仓库，新开一个分支，一次只改一件事。
2. 改了脚本，就补上或改好对应的测试。
3. 提交前跑这两条，都通过再发 Pull Request：

```bash
python3 scripts/check_repo.py
```

```bash
for t in skills/*/tests; do python3 -m unittest discover -s "$t" -t "$t" || break; done
```

4. 说明里写清楚：用的人会看到什么变化。

不收这些：API Key 或别人的私人资料；抄来的文字和代码；保证涨粉、保证过审这类说法；没写来源的平台规则。

## 版权

你提交的内容要是自己写的，或者有权提交。提交就表示你同意它按本仓库的[许可](LICENSE)发布，并允许 Pongfi 在自己的产品里使用。不同意请不要提交。
