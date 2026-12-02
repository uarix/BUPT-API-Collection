# 列表页与正文页

本页所有结构均于 **2026-12-02** 在真实站点复核。

> 站点是服务端渲染的 JSP，**没有列表 JSON 接口**。要数据只能请求 HTML 再解析。
> 下列 HTML 片段为了可读性省略了无关属性，实际页面属性顺序、引号风格都可能变，
> **建议用 HTML 解析器，不要写死正则**。

## 标准列表

### 请求

```
GET http://my.bupt.edu.cn/list.jsp?urltype=tree.TreeTempUrl&wbtreeid=1154
GET http://my.bupt.edu.cn/list.jsp?urltype=tree.TreeTempUrl&wbtreeid=1154&PAGENUM=2&totalpage=1623
```

| 参数 | 说明 |
| --- | --- |
| `urltype` | 固定 `tree.TreeTempUrl` |
| `wbtreeid` | 栏目 ID，见 [columns.md](columns.md) |
| `PAGENUM` | 页码，从 1 开始；第 1 页可以不带 |
| `totalpage` | 总页数。第 2 页起需要带上 |

- 每页 **20 条**
- 总页数从第 1 页的分页条里读，形如 `?totalpage=1623&PAGENUM=2&...`，
  正则 `totalpage=(\d+)` 即可；2026-12-02 时 `1154` 共 **1623 页**
- `PAGENUM` 超过总页数会返回空列表（不是 404）

### 条目结构

```html
<ul class="newslist list-unstyled">
    <li>
        <a href="xntz_content.jsp?urltype=news.NewsContentUrl&wbtreeid=1158&wbnewsid=138177"
           target="_blank"
           title="关于印发《北京邮电大学2026年工作要点》及任务分解的通知"
           style="">关于印发《北京邮电大学2026年工作要点》及任务分解的通知</a>
        <span class="author">党政办公室</span>
        <span class="time">2026-03-28</span>
    </li>
    ...
</ul>
```

| 字段 | 来源 | 说明 |
| --- | --- | --- |
| `title` | `<a title="...">` | 完整标题；个别模板没有 `title` 属性时退回标签内文本 |
| `author` | `<span class="author">` | 发布部门，可能为空 |
| `date` | `<span class="time">` | `YYYY-MM-DD`；讲座列表带时分 |
| `wbnewsid` | `href` 查询串 | 正文 ID，详情页的唯一键 |
| `wbtreeid` | `href` 查询串 | **条目自身所属栏目**，不是列表的栏目（见下） |
| `url` | `href` | 相对路径，需要补 `http://my.bupt.edu.cn/` |

### 易错点

1. **条目 `wbtreeid` ≠ 列表 `wbtreeid`。**
   `1154`（校内通知）是聚合栏目，汇总各部门通知。实测第 1 页的条目分别带有
   `1158`、`1744`、`1759`、`1934` 等 `wbtreeid`。
   正文页用列表的栏目 ID 或条目自己的 ID 都能打开，但**别拿它当列表栏目**用。

2. **首条可能是置顶项，日期顺序被打乱。**
   实测 2026-12-02 的第 1 页首条是 `2026-03-28` 的《2026 年工作要点》，
   后面才是 `2026-12-02`。所以：
   - 不要假设"当前页日期单调递减"
   - 想按日期截断（比如只抓到某个日期为止）要用整页的**最小日期**判断，
     并且不要在首条上提前 break

3. **标题会被截断。** 部分模板（尤其讲座）会把长标题截成带 `...` 的短串，
   `title` 属性也可能没有，此时完整标题要去正文页取。

## 讲座列表

```
GET http://my.bupt.edu.cn/jz_list.jsp?urltype=tree.TreeTempUrl&wbtreeid=1300&PAGENUM=1&totalpage=N
```

- 每页 **10 条**（不是 20）
- 结构与 `list.jsp` 不同：`<li>` 里直接是 `<a>` + `<span>`

```html
<li><a href="hy_content.jsp?urltype=news.NewsContentUrl&wbtreeid=1300&wbnewsid=144301">人工智能论坛第120期——……</a>
<span>2026-11-26 17:07</span></li>
```

- 日期带时分（`YYYY-MM-DD HH:MM`），没有发布部门
- 标题截断更普遍，且**没有 `title` 属性**，只能从正文取完整标题
- 正文模板是 `hy_content.jsp`，很多是海报图片，`text` 为空

## 正文

### 模板与栏目

```
GET http://my.bupt.edu.cn/{template}?urltype=news.NewsContentUrl&wbtreeid=<栏目>&wbnewsid=<ID>
```

| 模板 | 用于 |
| --- | --- |
| `xntz_content.jsp` | 校内通知 |
| `xnxw_content.jsp` | 校内新闻 |
| `hy_content.jsp` | 会议 / 讲座 |
| `content.jsp` | 通用兜底 |

`wbtreeid` 用列表的栏目 ID 或条目自己的都可以（实测两种都能正常返回）。
真正决定模板的是 **URL 里的 `{template}` 文件名**。

### 页面结构

```html
<h1 class="text-center" style="">关于开展2026年上半年北京地区全国大学英语四、六级考试报名工作的通知</h1>
<h1 style="text-align: end;"></h1>   <!-- 注意：后面还有一个空 h1 -->

<div class="singlemeta text-center">
    <span class="pmeta pdept"><i class="fa fa-university"></i> 发布部门：教务部</span>&nbsp;
    <span class="pmeta ptime"><i class="fa fa-calendar"></i> 发布时间： 2026-03-11</span>
    <span class="pmeta pviews"><script>_showDynClicks("wbnews", 1664271694, 137558)</script> 次</span>
</div>

<div id='vsb_content'><div class='v_news_content'>
    <p style="text-align:justify;...">正文第一段……</p>
</div></div>
```

几个必须知道的地方：

| 位置 | 取值方式 | 坑 |
| --- | --- | --- |
| 标题 | 第一个 `<h1 class="text-center">` | 后面还有一个空 `<h1>`，取第一个非空的 |
| 正文 | `id='vsb_content'` 的 `div` | **属性值是单引号**，写 `id="vsb_content"` 的正则会匹配不到 |
| 发布部门 | `.singlemeta` 里 `发布部门：` | 也写作`发布单位`；冒号有全角/半角两种 |
| 发布时间 | `.singlemeta` 里 `发布时间：` | 格式 `YYYY-MM-DD` |
| 阅读量 | `.pviews` 里的 `_showDynClicks("wbnews", <owner>, <id>)` | 页面里只有 JS 调用，真实数字要调[阅读量接口](clicks-and-dwr.md#阅读量接口) |

正文容器里嵌了 `<div class='v_news_content'>`，实际文字在外面还套了几层 `div`，
所以按 `vsb_content` 做深度计数是最稳的方式（参考实现就是这么做的）。

### 图片

正文里的图在 `#vsb_content` 内，形如：

```html
<img src="/__local/a/b/xxxxxxxx.png">
```

- 路径有 `/__local/`（站内资源）和 `/_vsl/`（图片服务）两种，都要补成绝对地址
- 部分图片带 `orisrc`（原图）属性，优先取 `orisrc`，没有再用 `src`
- 讲座/通知的海报常常是**唯一正文内容**，此时 `text` 为空，别当成解析失败

## 附件

附件是正文里的下载链接：

```html
<a href="/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=1664271694&wbfileid=...">附件1：合理便利申请表.doc</a>
```

```
GET http://my.bupt.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=<owner>&wbfileid=<id>
```

- `owner` 固定 `1664271694`
- 下载同样需要登录态，否则会拿到登录页而不是文件
- 文件名取自 `<a>` 的文本，注意可能带前后空白

## 解析建议

1. **列表用正则可以，正文用解析器。** 列表结构稳定、条目多，正则快；
   正文里引号风格不统一（`id='vsb_content'` 是单引号）、嵌套深，用
   `html.parser`（标准库）或 BeautifulSoup 更稳。
2. **拿不到时先区分"空"和"没登录"。** 未登录会返回 200 + `clogin.jsp` 页面，
   参见 [README.md](README.md#未登录时的两种表现都要处理)。
3. **尊重限速。** 翻页间隔 ≥ 1 秒，正文间隔同理。
