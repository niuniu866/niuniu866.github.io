# niuniu866.github.io

海尔净水器滤芯更换记录公开页（GitHub Pages）：<https://niuniu866.github.io/>

## 记录如何更新（维护者）

所有记录保存在 `data.json`，网页 `index.html` 自动读取展示，无需构建。

1. 在 GitHub 网页打开 [`data.json`](./data.json)，点右上角铅笔图标（Edit this file）。
2. 在 `records` 数组中新增一条（页面会按日期自动倒序排列）：

```json
{
  "date": "2026-12-26",
  "filters": ["1级 PP棉滤芯"],
  "filters_text": "1级 PP棉滤芯"
}
```

3. `filters` 可多选，级别名称支持：`1级 PP棉滤芯`、`2级 前置活性炭CTO`、`3级 RO反渗透膜`、`4级 后置活性炭`；写 `PP棉 / CTO / RO / 后置炭` 等简称也会被自动归类。
4. 提交到 `main` 分支后，GitHub Pages 约 1 分钟内自动更新。
5. 可同步把文件顶部的 `updated_at` 改为当前 UTC 时间（ISO 8601，例如 `2026-12-26T14:30:00+00:00`），页面会显示“更新于”。

> 也可以直接把更换日期和级别发给维护者，由其代为提交。

## 文件说明

- `index.html`：记录展示页（纯静态，读取 `data.json` 渲染）。
- `data.json`：记录数据，唯一需要日常维护的文件。
- `.github/workflows/pages.yml`：推送 `main` 后自动部署 GitHub Pages。
- `.github/workflows/sync-records.yml` 与 `sync_records.py`：早期从腾讯文档表格同步数据的脚本，**已停用定时触发**，仅保留备查，必要时可在 Actions 手动运行。
