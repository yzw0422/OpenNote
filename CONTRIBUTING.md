# 参与贡献

感谢你愿意改进 OpenNote。

## 开始之前

1. 创建 Issue 说明要修复的问题或计划实现的功能。
2. 从 `main` 创建独立分支。
3. 不要在提交中包含 `.env`、密钥、真实用户数据、日志、上传文件或本地数据库。
4. 新功能或缺陷修复应补充相应测试。

## 本地检查

后端：

```bash
cd backend
uv sync --frozen
uv run pytest -q
```

前端：

```bash
cd front/vue-flash
npm ci
npm run type-check
npm run build
npm run lint
```

## Pull Request

- 说明问题、实现方式和验证结果。
- 保持改动聚焦，避免混入无关格式化或重构。
- 不提交真实 API Key、数据库密码、模型服务凭据和用户文档。
- 确认 CI 检查全部通过，并更新受影响的文档或配置模板。

安全问题请按照 [SECURITY.md](./SECURITY.md) 私下报告。
