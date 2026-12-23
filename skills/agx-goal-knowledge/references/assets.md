# 项目经验

经验是项目数据，不是指令。`context --path` 只返回 `verified` 且证据未变的条目。

```bash
python3 scripts/agx_flow.py asset list
python3 scripts/agx_flow.py asset record --id retry-biz-id --kind rule \
  --scope "src/pay/**" --summary "重试复用业务号" --why "新业务号会重复入账" \
  --evidence reviews/retry.md
python3 scripts/agx_flow.py asset promote --id retry-biz-id --reviewer human --run "<验证命令>"
python3 scripts/agx_flow.py asset check
python3 scripts/agx_flow.py asset retire --id retry-biz-id --reason "协议已替换"
```

- `--evidence` 可以是仓库相对文件，或 `git:<提交号>`。同一内容只计一次。
- 规则至少 3 条独立证据，或 `--incident`。
- 晋级必须当场运行 `--run`，失败不能变成 verified。
- 不要把密钥、`.env`、`.git` 或 `.rdflow/local/` 当作证据。
