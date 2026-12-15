# 一汽大众 ID.4 CROZZ 软件版本3001 腾讯我的车微信定位不弹窗修复

适用于已验证的一汽大众 ID.4 CROZZ 3001.01。已有旧版修复的车机，请先用[旧版恢复程序](https://raw.githubusercontent.com/AlieZ777/fawvw-3001-tencentmycar-fix/6ec50efbf9a239d66bbd394b0e65e841de91e8b9/restore-stock.run)恢复原厂，再运行新版安装程序。旧版和新版的恢复程序同名，请勿混用；新版不会覆盖旧版安装。

[查看更新记录](CHANGELOG.md)

## 车机环境

| 项目 | 本车情况 |
| --- | --- |
| 车型 | 一汽大众 2024 款 ID.4 CROZZ |
| 车机硬件 | C15 |
| 出厂版本 | 2949 |
| 第一次 U 盘升级 | 2978.02 |
| 第二次 U 盘升级 | 3001.01 |

## 故障现象

在 2978.02 上，微信发来的地点能在车机弹窗。升到 3001.01 后，微信端和车机端仍都显示**已绑定**。微信发送定位时车机没有弹窗，官方 App 发送地点时车机能正常弹窗。

## 原版 3001 怎样处理收到的地点

1. **收坐标。** 车机在线服务向本地导航接口 `/navinterface/positions/` 提交坐标，导航建立坐标对象。接口返回 `HTTP 201` 和对象地址。
2. **收地点。** 在线服务向 `/navinterface/points/` 提交地点，`pointPosition` 指向刚建立的坐标对象，`source` 标明来源。实车对照中，微信的 `source` 为 `TENCENT`，官方 App 为 `POI2CAR`，两路收点均返回 `HTTP 201`。
3. **解析和回调。** 导航协议层根据 `pointPosition` 取坐标，把 `TENCENT` 转为内部类型 `1`，把 `POI2CAR` 转为 `0`，再经 `OnNotifyPOI2Car` 把地点交给导航界面。
4. **决定是否弹窗。** 界面在导航主程序 `MXNavi` 的 `CCellLib_Popup::DealPOISendToCar` 中按来源分流。微信进入带厂商检查的分支，官方 App 进入通用收点分支。

| 来源 | 原版 3001 的弹窗处理 |
| --- | --- |
| 微信 `TENCENT = 1` | 读取车机厂商编号。原版只允许编号 `4`（上汽大众）继续构造微信弹窗，模板为 `NC_PO_GLOBAL_CONFIRM_NAVI_RECEIVE_POI_WECHAT`。其他编号在这一步退出。 |
| 官方 App `POI2CAR = 0` | 走通用收点路径并使用手机地点模板 `NC_PO_GLOBAL_CONFIRM_NAVI_RECEIVE_POI_PHONE`，随后向 `/notificationmanager/popups/` 提交弹窗。 |

收点接口的 `201` 表明地点请求已被接收。弹窗是后续向 `/notificationmanager/popups/` 发出的另一笔请求。修复前盲测核对了车机实际收到的微信地点名称，随后观察到 App 的弹窗提交，微信地点在厂商判断处退出。

## 本次发现的问题

实车读取到的厂商编号是 **`5`**，而原版 3001 的微信分支只放行 **`4`**。同一台车因此出现了微信收到地点却无提示、官方 App 可以正常弹窗的现象。

## 本次修复方案

### 在车机本地生成修正版

安装程序上传到车机后，在车机上离线执行。它通过 `/usr/bin/bashbug` 确认是支持的 3001.01 构建，再核对 ARM64 架构、原厂 `MXNavi` 和两个关键库的 SHA-256，以及这三个文件实际所在的挂载模式。原厂文件通过校验且位于只读挂载时，安装器直接使用它们作为原厂来源。任一校验不通过就停止安装。

安装器从 `/lge/app_ro/navi/naviengine/package/vw/cn/MXNavi/MXNavi` 读取固件自带的原厂程序，用内置的 UPX 解包到可写目录中的一个新文件。在这个新文件的 `CCellLib_Popup::DealPOISendToCar` 中，微信分支改为同时放行厂商编号 `4` 和 `5`。生成结果通过校验后，发布到 `/data/lge/navi/fawvw-3001-tencentmycar-fix/payload/MXNavi`。只读分区里的程序保留原样，恢复时直接运行。

### 切换和备份 `navicore` 链接

安装器实际替换的是可写区的符号链接 `/data/lge/navi/navicore`。它指向整个导航包目录。

```text
安装前  /data/lge/navi/navicore → /lge/app_ro/navi/naviengine/package/vw/cn
安装后  /data/lge/navi/navicore → /data/lge/navi/fawvw-3001-tencentmycar-fix
```

切换前，安装器把链接原来指向的 `/lge/app_ro/navi/naviengine/package/vw/cn` 写入 `/data/lge/navi/fawvw-3001-tencentmycar-fix/navicore.target`，并把这份文本的 SHA-256 保存为同目录下的 `navicore.target.sha256`。`navicore.target` 是恢复程序读取的路径备份，车机启动导航时读取的符号链接是 `/data/lge/navi/navicore`。

链接切换后，安装器重启导航服务。车机沿着 `navicore` 找到修复目录中的 `MXNavi/MXNavi` 启动脚本，再由该脚本校验并启动 `payload/MXNavi`。安装过程中设有自动回退定时器，修正版启动异常时可将链接切回原厂。以后启动时若固件或导航组件校验不通过，启动脚本会直接执行当前原厂程序。

### 修复目录里的文件有什么用

原厂启动流程按导航包内的固定路径查找启动入口、配置、动态库、导航数据和版本文件。修复包沿用这些路径，通过符号链接引用原厂资源。

安装后的目录如下。`→` 表示符号链接，`lib*.so*` 概括多个原厂动态库链接。

```text
/data/lge/navi/fawvw-3001-tencentmycar-fix/
├── MXNavi/
│   ├── MXNavi
│   ├── config → 原厂包/MXNavi/config
│   └── lib*.so* → 原厂包/MXNavi/ 下对应的动态库
├── payload/
│   └── MXNavi
├── MXNaviData → 原厂包/MXNaviData
├── navi_version → 原厂包/navi_version
├── navicore.target
├── navicore.target.sha256
└── .fawvw-popup-r1
```

| 条目 | 用途 |
| --- | --- |
| `MXNavi/` | 原厂启动流程使用的程序目录，包含启动入口和原厂依赖链接。 |
| `MXNavi/MXNavi` | 启动脚本。核对固件标记和文件 SHA-256 后选择要运行的导航程序。 |
| `MXNavi/config` 和 `MXNavi/lib*.so*` | 导航按原有位置读取配置和动态库时，链接将它引到原厂目录。 |
| `payload/MXNavi` | 在车机上解包并修补后生成的导航程序。 |
| `MXNaviData` 和 `navi_version` | 指回原厂的导航数据目录和版本文件。 |
| `navicore.target` 和 `navicore.target.sha256` | 安装前 `/data/lge/navi/navicore` 指向的原厂路径及这份路径备份的 SHA-256。 |
| `.fawvw-popup-r1` | 修复目录标记，供恢复程序识别和清理。 |

### 如何恢复原厂导航

恢复程序只接受 `navicore` 当前指向原厂目录或新版修复目录。需要切回时，它会校验原厂 `MXNavi`，并检查正在使用的修复目录归属；无法确认时不改链接。切回原厂后，它会重启并确认导航进程；如果原厂导航已经正常运行，则不重启。确认原厂导航运行后，才清理可验证归属的修复目录。此版本只管理新命名的安装，不迁移或清理旧安装。路径备份或其他残留无法验证时会留下并提示；已经确认恢复到原厂但仍有残留时退出码为 `2`。

新安装和恢复使用 `flock` 互斥，缺少该命令会在改动导航之前退出。固件不匹配时安装程序以非零状态退出，不会安装。

## 从连接车机到安装或恢复

安装和恢复在车机上离线运行。安装程序内置解包工具，两个程序通过车机已有的本地命令处理固件文件及导航服务。PuTTY 和 WinSCP 使用电脑到车机的本地连接。

### 第一步　用 PuTTY 连接车机

1. 车辆停稳后，将电脑接入能访问车机 SSH 服务的网络。打开 PuTTY，在 `Host Name` 填写自己车机的 SSH 地址，在 `Port` 填写车机的 SSH 端口。本车使用 `22`。
2. 在 `Connection type` 选择 `SSH`，点击 `Open`。核对车机主机密钥后，在 `login as:` 输入 `root`，使用自己车机的维护凭据登录。
3. 安装与恢复命令都在这个 PuTTY 窗口执行。

### 第二步　上传两个程序

下载两个程序到电脑并保留文件名。用 WinSCP 的 SCP 协议连接车机，地址、端口和 PuTTY 相同，用户名填写 `root`。以**二进制模式**上传到车机的 `/data/lge/navi/`。这是持久目录，重启后仍可执行恢复程序。 [下载新版安装程序](https://raw.githubusercontent.com/AlieZ777/fawvw-3001-tencentmycar-fix/refs/heads/main/install-fix.run) · [下载新版恢复程序](https://raw.githubusercontent.com/AlieZ777/fawvw-3001-tencentmycar-fix/refs/heads/main/restore-stock.run)

两个程序执行时先自动做 SHA-256 自检。校验通过后才继续处理导航，数据不匹配时会在 SSH 终端提示并停止。用于独立核对下载文件的完整 SHA-256 值如下，正常安装和恢复只需要执行对应程序。 [校验清单](SHA256SUMS)

<!-- BEGIN GENERATED CHECKSUMS -->
| 下载文件 | SHA-256 |
| --- | --- |
| `install-fix.run` | `17dd8f049eb1e4fa15f34bbb6736bde8bc09fb0cd5fc267842a0f60b9de7421f` |
| `restore-stock.run` | `b8c3fc7ac276556a7d726af3d6890555e2908788f540ff9b7433aad6a5c2de38` |
<!-- END GENERATED CHECKSUMS -->

### 第三步　安装修复版

在 PuTTY 的车机终端执行下面这条命令。`/bin/sh` 读取脚本，上传文件可读即可，例如权限为 `0644`。

```sh
/bin/sh /data/lge/navi/install-fix.run
```

看到「安装成功，修正版导航已启动」后，分别用微信和官方 App 发送地点。还可以在整机重启后复测微信定位弹窗。

### 第四步　需要回退时恢复原厂

重新连接车机后，使用 `/data/lge/navi` 下已上传的文件。在车机终端执行以下命令。

```sh
/bin/sh /data/lge/navi/restore-stock.run
```

完全恢复并清理时，会显示「已恢复原厂导航并清理修复目录」，退出码为 `0`。如果显示「原厂导航已恢复，以下残留未清理」，退出码为 `2`，表示导航已恢复，只是部分文件被保留，请不要把它当成恢复失败或自行强删。两种情况都会报告原厂运行文件 `/lge/app_ro/navi/naviengine/package/vw/cn/MXNavi/MXNavi`。恢复到原厂 3001.01 后，微信弹窗重新受原厂厂商判断控制。

## 实车验证

**2026-12-14 新版复测：**先卸载旧版，确认原厂导航启动，再安装新版。确认运行的是新版导航，车主用微信再次发送地点，车机正常弹窗。下方截图为此前的实车验证记录。

实车此前已验证同一修正版可使微信和官方 App 分别弹窗，微信弹窗提交返回 `HTTP 201`。车主在整机重启后也确认微信可正常收点。恢复后已确认导航链接和运行中的进程都指回原厂，修复目录已清理。

**安装成功，修正版导航已启动**

![车机终端显示安装成功和修正版 MXNavi 路径](images/修复.png)

**微信发送的地点在车机弹窗**

![车机显示收到来自微信的目的地](images/车机接收定位.jfif)

**恢复成功，导航已回到原厂程序**

![车机终端显示原厂 SHA-256 校验通过及恢复后的程序路径](images/恢复.png)

## 源码与校验值

补丁位置和指令字节可以在安装脚本中核对。恢复和自检模板也在 `scripts/`。 [安装脚本模板](scripts/install-fix.sh.in) · [恢复脚本模板](scripts/restore-stock.sh.in)

| 文件 | SHA-256 |
| --- | --- |
| 只读分区中的原厂 `MXNavi` | `51225cb0b8400c066df28cccd219df72ffae63d777d5fd12787cd2835acdc72b` |
| 在车机上生成的未修补解包文件 | `c8131447c127b73fcb5dfd519cf8b23a2f5fd569d0c349ec3c2fad04a7fbabb6` |
| 修正版 `MXNavi` | `5ca5566dc3eb0231aa8c97970534ebcf515506fe6a0427ff4b43a7bf66b9ecfc` |

内置解包器为 UPX 5.3.1 Linux ARM64，源代码和许可文件在 `third-party/upx/`。重新生成两个 `.run` 文件和校验清单时，从官方发布包解出 Linux ARM64 的 `upx`，再运行 `node scripts/build-car-installer.mjs /path/to/upx`。 [UPX 5.3.1 发布页](https://github.com/upx/upx/releases/tag/v5.3.1)

## 致谢

- 感谢 NullYing 和 vw-id-headunit-lab 分享大众 ID 车机的研究资料和开源项目，以及对大众 ID 车机 root 研究和维护实践的贡献。 [NullYing](https://github.com/NullYing)、[vw-id-headunit-lab](https://github.com/vw-id-headunit-lab)

## 免责声明

这是针对文中实测环境整理的第三方修复方案，适用范围以安装程序的车辆固件校验为准。请在车辆停稳并取得车机维护权限后操作。安装和恢复会重启导航服务，可能导致车机暂时无法使用导航。使用者应自行确认适用性并承担操作风险。

## 赞赏

要是这个项目恰好帮上了你，欢迎打赏支持一下，好让我有底气接着折腾。多谢 :)
<img src="images/buymecoffee.jpeg" alt="赞赏码" width="200">


历史试运行脚本保留供参考，使用旧路径；新安装和恢复只使用本页发布的两个 `.run` 文件。

## 离线回归检查

在开发机运行 `python3 tests/test_install_restore.py`。测试使用临时目录和模拟的车机接口，覆盖安装、启动失败回退、锁释放、残留目录及不匹配固件，不连接车机。发布前用同一个 UPX 输入执行 `node scripts/build-car-installer.mjs /path/to/upx --check`，确认两个 `.run`、`SHA256SUMS` 和本页的校验清单来自同一套源码。
