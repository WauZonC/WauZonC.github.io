---
title: '用 Astro 7 搭建静态个人主页'
description: '从零建站的完整记录：路由设计、Content Collections 的 Astro 7 新写法，以及构建期 schema 校验的真实踩坑。'
pubDate: 2026-10-11
updatedDate: 2026-11-03
tags:
  - Astro
  - 建站
  - Markdown
draft: false
---

这个站点是用 Astro 7 从零搭起来的：文章与项目条目写成 Markdown，页面在构建期生成 HTML，产物托管在 GitHub Pages 上。这篇记录选型理由和一路上踩到的坑。最初的版本没有客户端 JavaScript；后来加入了少量内联脚本，用于按日期选择背景照片、保存选择与切换背景。

## 为什么选 Astro

- **内容优先**：一篇文章就是一个 `.md` 文件，发文章不需要改页面代码。
- **静态输出**：导航与排版由 HTML + CSS 完成，适配 GitHub Pages；背景切换等交互再按需补充少量脚本。
- **构建期校验**：frontmatter 由 schema 校验，字段缺失直接在构建阶段报错，而不是等上线后才发现页面渲染异常。

## 页面结构

站点有首页、关于、博客列表、博客详情、项目和 404 六类页面，其中博客详情按内容生成。英文页面位于 `/en/` 下，目前正文尚待翻译。文章与项目条目放在 `src/content/` 的对应集合中，页面负责取数据与渲染——这条边界让「加内容」和「改样式」互不干扰。

## Astro 7 里踩到的坑

1. **集合定义文件的位置变了**：必须放在项目根的 `src/content.config.ts`。放到旧的 `src/content/config.ts` 会直接抛 `LegacyContentConfigError`，构建立刻中止。
2. **必须显式声明 loader**：Content Layer API 里每个集合都要写 `loader: glob({ pattern, base })`，旧版「`type: 'content'` + 目录约定」的写法已经不可用。
3. **`z` 要从 `astro/zod` 导入**：从 `astro:content` 导入 `z` 已被标记弃用。
4. **渲染入口变成 `render(entry)`**：不再是 `entry.render()`。
5. **frontmatter 不合法时构建会以非 0 退出码中止**（Windows 上观测到的退出表现是 `0xC0000409`），日志里能看到 `[InvalidContentEntryDataError]`，并指明是哪个集合、哪个条目、哪个字段。第一次遇到会以为环境崩了，其实这正是校验在按预期工作。

另外一个和脚手架有关的经验：`pnpm create astro` 在**非空目录**里运行会覆盖同名的 `README.md` 与 `.gitignore`。如果仓库里已经有这两个文件，脚手架最好放在仓库外的临时目录里跑，只把需要的产物取回来。

## 怎么验收

- `pnpm check` 与 `pnpm build` 都以退出码 0 完成；构建成功本身不代表类型检查通过；
- 检查脚本的实际用途与行为。当前每页有 1 个 JSON 数据标签和 2 段可执行内联脚本，虽然没有额外 `.js` 文件，浏览器仍然执行 JavaScript；
- 375px 与 1440px 两档、每条路由各测一次横向溢出。

最后一条对我来说最有用：把「没有横向滚动」变成一条可以自动测的断言，比肉眼看着顺眼可靠得多。样式上这件小事也一样——玻璃拟态依赖 `backdrop-filter`，所以额外用 `@supports` 给不支持它的浏览器留了不透明的实色兜底，保证正文对比度不受影响。
