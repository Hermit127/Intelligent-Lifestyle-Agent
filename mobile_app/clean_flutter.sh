#!/bin/bash

# Flutter 完整清理脚本

echo "🧹 开始清理 Flutter 缓存..."

# 1. 停止所有 Flutter 进程
echo "1️⃣ 停止所有 Flutter 进程..."
pkill -f "flutter" 2>/dev/null || true
pkill -f "dart" 2>/dev/null || true

# 2. Flutter clean
echo "2️⃣ 执行 flutter clean..."
flutter clean

# 3. 删除 build 目录
echo "3️⃣ 删除 build 目录..."
rm -rf build/
rm -rf ios/build/
rm -rf android/build/
rm -rf android/app/build/
rm -rf android/.gradle/

# 4. 删除生成的文件
echo "4️⃣ 删除生成的文件..."
rm -rf .dart_tool/
rm -f .flutter-plugins
rm -f .flutter-plugins-dependencies
rm -f pubspec.lock

# 5. 删除 iOS Pods
echo "5️⃣ 删除 iOS Pods..."
rm -rf ios/Pods/
rm -rf ios/.symlinks/
rm -f ios/Podfile.lock

# 6. 重新获取依赖
echo "6️⃣ 重新获取依赖..."
flutter pub get

# 7. 生成本地化文件
echo "7️⃣ 生成本地化文件..."
flutter gen-l10n

echo "✅ Flutter 清理完成！"
echo ""
echo "现在可以运行: flutter run"
