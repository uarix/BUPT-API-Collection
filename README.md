<p align="center">  
    <img src="./image/README/logo.png" width="250" height="200" alt="BUPT Logo"/>  
</p>  

<h1 align="center">🎓 北京邮电大学 API 收集整理</h1>  

<p align="center">  
    <a href="https://github.com/uarix/BUPT-API-Collection/issues">  
        <img src="https://img.shields.io/github/issues/[YourUsername]/bupt-api-collection?style=flat-square&color=red" alt="GitHub issues"/>  
    </a>  
    <a href="https://github.com/uarix/BUPT-API-Collection/stargazers">  
        <img src="https://img.shields.io/github/stars/[YourUsername]/bupt-api-collection?style=flat-square&color=yellow" alt="GitHub stars"/>  
    </a>  
    <a href="https://github.com/uarix/BUPT-API-Collection/network">  
        <img src="https://img.shields.io/github/forks/[YourUsername]/bupt-api-collection?style=flat-square&color=blue" alt="GitHub forks"/>  
    </a>  
    <a href="https://github.com/uarix/BUPT-API-Collection/blob/main/LICENSE">  
        <img src="https://img.shields.io/badge/License-MIT-green.svg?style=flat-square" alt="License"/>  
    </a>  
</p>  

<p align="center">  
    <strong>🚀 野生 API 文档 · 持续更新中</strong>  
</p>  

## 📖 项目简介  

本项目致力于收集和整理北京邮电大学（BUPT）各类系统和平台的 API，为开发者提供全面、准确的接口文档。  

### 🎯 项目目标  

- 📋 收集 BUPT 各类系统 API  
- 🔍 提供清晰、详细的接口文档 

## ⚠️ 使用声明  

1. 本项目仅供学习和技术研究，**严禁用于任何非法用途**  
2. 使用这些接口时请遵守学校相关规定和网络使用准则

## 🗂️ API 文档目录  

### 🏫 信息服务门户 API（my.bupt.edu.cn）

> 校内通知、校内新闻、学术讲座、公示公告都在这一套 JSP 站点下，**没有 JSON 列表接口**，
> 列表和正文都是服务端渲染的 HTML。详见 [docs/portal/README.md](docs/portal/README.md)。

- [x] 认证与通用约定
  - [x] 登录态（`JSESSIONID`）与未登录时的两种表现
  - [x] 栏目 `wbtreeid` 对照表（[82 个](docs/portal/columns.md)）
- [x] 列表与正文
  - [x] `list.jsp` 标准列表（20 条/页，含分页参数）
  - [x] `jz_list.jsp` 讲座列表（10 条/页）
  - [x] 正文模板与 HTML 解析要点
  - [x] 附件下载
- [x] 阅读量与辅助接口
  - [x] 4 个点击量接口（JSON / 纯文本）
  - [x] DWR 搜索频率校验、搜索验证码
  - [x] 会改数据、**不要调用**的接口清单
- [x] 参考客户端 [`bupt_portal.py`](bupt_portal.py)

### 🏫 教务系统 API  

- [ ] 课程信息查询  
  - [ ] 课程列表获取  
  - [ ] 课程详细信息  
  - [ ] 课程安排查询  

- [ ] 成绩管理  
  - [ ] 成绩查询接口  
  - [ ] 学分  

- [ ] 选课系统  
  - [ ] 可选课程列表  
  - [ ] 课程选择  
  - [ ] 退选管理  

- [ ] 课表管理  
  - [ ] 个人课表  
  - [ ] 变更通知  

### 📚 图书馆系统 API  

- [ ] 馆藏查询  
  - [ ] 书籍检索  
  - [ ] 馆藏状态  
  - [ ] 借阅历史  

- [ ] 借阅管理  
  - [ ] 当前借阅信息  
  - [ ] 续借操作  
  - [ ] 预约功能  

### 💻 校园网络 API  

- [ ] 网络认证  
  - [ ] 登录接口  

### 💳 一卡通系统 API  

- [ ] 财务管理  
  - [ ] 余额查询  
  - [ ] 交易记录  

### 👥 学生服务平台 API  

- [ ] 个人信息  
  - [ ] 基本信息查询  


## 🤝 参与贡献  

欢迎对本项目感兴趣的开发者参与贡献！  

### 贡献方式  

1. Fork 本仓库  
2. 创建新分支 (`git checkout -b feature/AmazingFeature`)  
3. 提交修改 (`git commit -m 'Add some AmazingFeature'`)  
4. 推送到分支 (`git push origin feature/AmazingFeature`)  
5. 提交 Pull Request  


## 🌟 鸣谢  

感谢所有为项目做出贡献的开发者


## 📜 开源协议  

本项目采用 MIT 开源协议 - 详见 [LICENSE](LICENSE) 文件  

---  

<p align="center">  
    🚧 持续建设中，欢迎Star和关注 🚧  
</p>