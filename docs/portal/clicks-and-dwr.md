# 阅读量、DWR 与站点搜索

本页接口除标注外均于 **2026-12-02 实测**。
所有路径都以 `http://my.bupt.edu.cn` 为 Base URL，且都需要登录态。

## 阅读量接口

站点唯一的"真 JSON 接口"就是这几个。`owner` 全站固定 `1664271694`。

| 接口 | 返回 | 本次实测 |
| --- | --- | --- |
| `.../click/batchclicktimes.jsp` | JSON 数组 | ✅ |
| `.../click/clicktimes.jsp` | JSON 对象 | ✅ |
| `.../click/dynclicksbatch.jsp` | 逗号分隔纯文本 | ✅ |
| `.../click/dynclicks.jsp` | 单个纯文本数字 | ✅ |

公共前缀：`/system/resource/code/news/click/`

### 批量（推荐）：batchclicktimes.jsp

```
GET /system/resource/code/news/click/batchclicktimes.jsp
    ?wbnewsid=137558,142020
    &owner=1664271694
    &type=wbnews
    &randomid=n
```

实测返回（`2026-12-02`）：

```json
[{"wbnewsid":137558,"clicktime":4578,"randomid":"n"},
 {"wbnewsid":142020,"clicktime":5191,"randomid":"n"}]
```

- `wbnewsid` 是 **number**，不是字符串，解析后记得统一类型
- `wbnewsid` 一次可以传多个（逗号分隔）；建议每次不超过 40 个
- 传入不存在的 ID 时对应条目直接不出现在数组里，不会报错

### 单条：clicktimes.jsp

```
GET /system/resource/code/news/click/clicktimes.jsp?wbnewsid=137558&owner=1664271694&type=wbnews&randomid=n
```

```json
{"randomid":"n","wbshowtimes":4578,"wbnewsid":137558}
```

注意字段名是 **`wbshowtimes`**，和批量接口的 `clicktime` 不一样。

### 纯文本：dynclicksbatch.jsp / dynclicks.jsp

```
GET .../dynclicksbatch.jsp?clickids=137558,142020&owner=1664271694&clicktype=wbnews
→ 4578,5191

GET .../dynclicks.jsp?clickid=137558&owner=1664271694&clicktype=wbnews
→ 4578
```

参数名也不一样：批量用 `clickids` + `clicktype`，单条用 `clickid` + `clicktype`
（注意是 `clicktype` 而不是 `type`）。返回顺序与传入顺序一致。

### 页面里的打点

正文页的阅读量位置不直接写数字，而是埋了一个 JS 调用：

```html
<span class="pmeta pviews"><script>_showDynClicks("wbnews", 1664271694, 137558)</script> 次</span>
```

想拿真实数字必须调上面的接口，别去正则匹配页面。

## ⚠️ 会改数据、不要调用的接口

以下接口**会累加浏览量或写入统计**，本项目一律不调用：

| 接口 | 行为 |
| --- | --- |
| `.../click/addclicktimes.jsp?wburlid=&owner=&type=` | **点击量 +1** |
| `/system/resource/code/datainput.jsp?owner=&e=1&w=&h=&treeid=&refer=&pagename=&newsid=` | **浏览统计打点，+1** |

这两个都只是"记一次浏览"，对账号没有别的用处，但会污染站点统计，
在别人的数据上刷点击也不合适。参考实现里没有它们。

## DWR 频率校验

站点的搜索表单在提交前会用 DWR 做一次频率校验，路径是 `/system/dwr`：

| 方法 | 用途 |
| --- | --- |
| `NewsSearchDWR.setSession()` | 初始化搜索会话 |
| `NewsSearchDWR.isSearchformName(p1)` | 表单名频率校验 |
| `NewsSearchDWR.isSearch()` | 提交前频率校验，返回 `false` 就要输验证码 |

调用形态：

```
POST /system/dwr/call/plaincall/NewsSearchDWR.isSearch.dwr
```

> 这部分来自前端 JS 分析与此前测试，**本次未复测**（调用会消耗搜索频率额度）。
> 由于站点搜索本身已经坏了（见下），实际用途有限，列在这里供排查参考。

## 验证码

搜索触发风控后会要求输入验证码，图片地址：

```
GET /system/resource/code/news/newsearch/createimage.jsp
```

实测返回 `200`，`Content-Type: image/jpeg;charset=UTF-8`，约 **1.2 KB**，
JPEG magic `FF D8 FF`。

## 站点搜索：当前是坏的

```
POST /fz_ssjg.jsp?wbtreeid=1154
     entrymode=2
     researchvalue=false
     condition=-1
     INTEXT2=<base64(关键词)>
     INTEXT=
     FindButton=搜索
     wbtreeids=<栏目 ID 串>
```

实测（2026-12-02）：返回一个**空壳结果页**，页面里没有"共 N 条"，
不是"0 条命中"。浏览器里同样搜不出内容，属于站点自身故障，
不是参数写错、也不是频率限制。

另外 `/search.portal` 直接 404（此前测试）。

**替代方案**：翻列表页 + 本地过滤标题。参考实现没有内置搜索，
因为要覆盖全文就必须把正文都抓下来本地建索引，那是另一个工程量级的事。

## 限速建议

| 场景 | 建议间隔 |
| --- | --- |
| 翻列表页 | ≥ 1 秒 |
| 抓正文 | ≥ 1 秒 |
| 批量阅读量 | ≥ 1 秒（每 40 条一次请求） |

站点有频率限制，触发后会要求验证码，得不偿失。参考实现默认 1.5 秒，
并在一次要翻超过 50 页时给出提醒。
