---
title: 个人主页（本站）
description: 用 Astro 7 构建的静态个人主页：文章与项目条目由 Markdown 管理，以少量内联脚本提供照片背景切换，托管于 GitHub Pages。
tech:
  - Astro
  - Markdown
  - CSS
  - GitHub Pages
featured: true
order: 90
---

**设计要点**

- **内容驱动**：文章与项目条目都是 `src/content/` 下的 Markdown 文件，frontmatter 由构建期 schema 校验；新增一篇内容不需要改任何页面代码
- **静态输出与少量交互**：导航与正文由静态 HTML 提供；两段内联 JavaScript 负责背景日期映射、选择保存和切换，不额外加载 JavaScript 文件
- **样式**：原生 CSS 实现照片背景与液态玻璃面板，为不支持 `backdrop-filter` 的浏览器提供实色兜底；主题切换目前关闭，保留照片较明亮的外观设置
- **可读性**：375px 与 1440px 两档分别验证过没有横向滚动

**为什么值得记一笔**

这是我把「内容怎么写」和「页面怎么长」分开的一次实践：页面只管取数据与渲染，内容的增删完全落在 Markdown 文件里——所以后来往站里加文章时，一行 `.astro` 代码都不用动。
