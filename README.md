# AquaFlow · 喝水提醒

一个基于 PyQt6 的桌面喝水提醒小工具。

![icon](icon.png)

## 功能

- 双水柱可视化对比 **计划建议量** 与 **实际饮水量**
- 自定义每日目标、提醒时段、提醒频率（30 / 60 分钟）
- 系统托盘常驻，到点托盘气泡 + 自定义铃声提醒
- **历史统计**：折线图查看 7 天 / 30 天 / 全部记录
- Claude 风格暖色界面

## 运行（开发）

```powershell
pip install PyQt6 Pillow
py water_remind.py
```

## 打包成 EXE

```powershell
py -m PyInstaller water_remind.spec --noconfirm
# 产物：dist\AquaFlow.exe
```

## 生成安装包

需要先安装 [Inno Setup 6](https://jrsoftware.org/isdl.php)：

```powershell
winget install JRSoftware.InnoSetup
& "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" installer.iss
# 产物：installer\AquaFlow-Setup-<version>.exe
```

## 重新生成图标

```powershell
py generate_icon.py
```

会输出 `icon.png`（1024×1024）和 `icon.ico`（多分辨率 16~256）。

## 数据存储

用户数据保存在 `%APPDATA%\AquaFlow\water_data.json`，应用升级不会丢失。

## 版本

当前版本：**2.0.0**
