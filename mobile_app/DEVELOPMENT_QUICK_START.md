# Flutter 前端快速开发指南

## 🚀 快速启动

### 1. 启动模拟器
在 Android Studio 中启动模拟器，或运行：
```bash
flutter emulators --launch Medium_Phone_API_36.1
```

### 2. 检查设备连接
```bash
flutter devices
```
应该看到：`emulator-5554` 或类似设备

### 3. 运行应用
```bash
cd /Users/Zhuanz/Projects/Intelligent-Lifestyle-Agent/mobile_app
flutter run -d emulator-5554
```

### 4. 热重载
修改代码后，在终端按 `r` 立即看到效果！

## 📝 开发工作流

### 修改 UI
1. 打开对应的 `screens/` 文件
2. 修改 Widget 代码
3. 保存文件
4. 终端按 `r` 热重载
5. 在模拟器上查看效果

### 添加新页面
1. 在 `lib/screens/` 创建新文件
2. 编写 StatefulWidget 或 StatelessWidget
3. 在 `lib/core/router/app_router.dart` 添加路由
4. 使用 `context.push('/path')` 导航

### 调用 API
1. 在 `lib/services/api_service.dart` 添加方法
2. 在页面中调用 `ApiService().yourMethod()`
3. 使用 `async/await` 处理异步
4. 显示 Loading 状态
5. 处理成功/失败情况

### 状态管理
1. 使用 `context.read<Provider>()` 调用方法
2. 使用 `context.watch<Provider>()` 监听变化
3. Provider 中调用 `notifyListeners()` 通知更新

## 🎨 常用组件

### 渐变容器
```dart
Container(
  decoration: BoxDecoration(
    gradient: LinearGradient(
      colors: [color1, color2],
    ),
    borderRadius: BorderRadius.circular(20),
  ),
  child: ...,
)
```

### 卡片式按钮
```dart
SizedBox(
  width: double.infinity,
  height: 56,
  child: ElevatedButton.icon(
    onPressed: onPressed,
    icon: Icon(icon),
    label: Text(text),
  ),
)
```

### Loading 按钮
```dart
ElevatedButton(
  onPressed: isLoading ? null : onPressed,
  child: isLoading
    ? CircularProgressIndicator(...)
    : Text('按钮文字'),
)
```

### FilterChip 多选
```dart
FilterChip(
  label: Text(label),
  selected: isSelected,
  onSelected: (selected) {
    setState(() {
      if (selected) {
        selectedItems.add(item);
      } else {
        selectedItems.remove(item);
      }
    });
  },
)
```

## 🐛 常见问题

### Q: 修改代码后没有效果？
A: 按 `r` 热重载，或按 `R` 热重启

### Q: 出现编译错误？
A: 
```bash
flutter clean
flutter pub get
flutter run
```

### Q: 模拟器连接不上？
A: 
1. 确保模拟器已启动
2. 运行 `flutter devices` 检查
3. 重启模拟器

### Q: API 调用失败？
A: 
1. 检查 API 地址：`lib/core/constants/api_constants.dart`
2. Android 模拟器使用 `10.0.2.2:8000`
3. 确保后端服务在运行

## 📦 项目结构

```
lib/
├── main.dart                 # 入口文件
├── core/
│   ├── constants/           # API 地址等常量
│   ├── router/              # 路由配置
│   └── theme/               # 主题配置
├── models/                  # 数据模型
├── providers/               # 状态管理
├── services/                # API 服务
└── screens/                 # 所有页面
    ├── splash_screen.dart   # 启动页
    ├── auth/                # 登录注册
    ├── home/                # 首页
    ├── dining/              # 餐饮功能
    ├── travel/              # 旅游功能
    └── user/                # 用户中心
```

## 🎯 开发技巧

### 1. 使用 Cursor AI
- 选中代码，按 `Cmd+K` 询问或修改
- 让 AI 帮你生成重复的代码
- 让 AI 解释复杂的逻辑

### 2. Flutter DevTools
```bash
flutter pub global activate devtools
flutter pub global run devtools
```
可以查看 Widget 树、性能、网络请求等

### 3. 代码格式化
```bash
dart format lib/
```

### 4. 代码分析
```bash
flutter analyze
```

### 5. 查看依赖
```bash
flutter pub deps
```

## 🎨 设计资源

- [Material Design 3](https://m3.material.io/)
- [Flutter Widget 目录](https://flutter.dev/docs/development/ui/widgets)
- [Dart 语言教程](https://dart.dev/guides)
- [Flutter 实战](https://book.flutterchina.club/)

## ✅ 开发检查清单

开始开发前：
- [ ] Flutter 环境已安装
- [ ] Android Studio 已配置
- [ ] 模拟器已创建并能启动
- [ ] 项目依赖已安装（flutter pub get）
- [ ] API 地址已配置正确

开发过程中：
- [ ] 代码格式化（dart format）
- [ ] 代码分析无错误（flutter analyze）
- [ ] 测试基本功能
- [ ] 检查 UI 在不同屏幕尺寸下的表现

提交前：
- [ ] 清理调试代码
- [ ] 删除 console.log
- [ ] 更新文档
- [ ] 测试完整流程

---

**快速开发，享受 Flutter！** 🚀

