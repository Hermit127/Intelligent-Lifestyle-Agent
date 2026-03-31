import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:geolocator/geolocator.dart';
import 'package:flutter/foundation.dart';

/// 天气服务
/// 
/// 使用高德地图API获取实时天气信息
class WeatherService {
  // 高德地图API Key
  static const String _amapKey = '476f2a1254a75e35740c3551683deddb';
  
  // 是否启用真实天气功能（false=使用模拟数据，true=调用高德API）
  static const bool _enableRealWeather = true;
  
  /// 获取当前位置
  Future<Position?> getCurrentLocation() async {
    try {
      // 检查定位服务是否开启
      bool serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        debugPrint('定位服务未开启');
        return null;
      }

      // 检查定位权限
      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
        if (permission == LocationPermission.denied) {
          debugPrint('定位权限被拒绝');
          return null;
        }
      }

      if (permission == LocationPermission.deniedForever) {
        debugPrint('定位权限被永久拒绝');
        return null;
      }

      // 获取当前位置（超时时间120秒）
      return await Geolocator.getCurrentPosition(
        desiredAccuracy: LocationAccuracy.high,
        timeLimit: const Duration(seconds: 120),
      );
    } catch (e) {
      debugPrint('获取位置失败: $e');
      return null;
    }
  }

  /// 获取天气信息
  /// 
  /// 使用高德天气API
  /// 文档: https://lbs.amap.com/api/webservice/guide/api/weatherinfo
  Future<Map<String, dynamic>?> getWeather({
    required double latitude,
    required double longitude,
  }) async {
    try {
      // 先通过坐标获取城市编码
      final geocodeUrl = 'https://restapi.amap.com/v3/geocode/regeo?'
          'key=$_amapKey&'
          'location=$longitude,$latitude&'
          'extensions=base&'
          'output=json';

      final geocodeResponse = await http.get(
        Uri.parse(geocodeUrl),
      ).timeout(const Duration(seconds: 60));
      
      debugPrint('逆地理编码响应: ${geocodeResponse.body}');
      
      if (geocodeResponse.statusCode == 200) {
        final geocodeData = json.decode(geocodeResponse.body);
        
        if (geocodeData['status'] == '1') {
          final adcode = geocodeData['regeocode']?['addressComponent']?['adcode'];
          
          if (adcode != null) {
            // 获取天气信息
            final weatherUrl = 'https://restapi.amap.com/v3/weather/weatherInfo?'
                'key=$_amapKey&'
                'city=$adcode&'
                'extensions=base&'
                'output=json';

            final weatherResponse = await http.get(
              Uri.parse(weatherUrl),
            ).timeout(const Duration(seconds: 60));
            
            debugPrint('天气API响应: ${weatherResponse.body}');
            
            if (weatherResponse.statusCode == 200) {
              final weatherData = json.decode(weatherResponse.body);
              
              if (weatherData['status'] == '1' && 
                  weatherData['lives'] != null && 
                  (weatherData['lives'] as List).isNotEmpty) {
                final live = weatherData['lives'][0];
                
                return {
                  'city': live['city'] ?? '--',
                  'weather': live['weather'] ?? '--',
                  'temperature': live['temperature'] ?? '--',
                  'windDirection': live['winddirection'] ?? '--',
                  'windPower': live['windpower'] ?? '--',
                  'humidity': live['humidity'] ?? '--',
                  'reportTime': live['reporttime'] ?? '',
                };
              }
            }
          }
        }
      }
      
      return null;
    } catch (e) {
      debugPrint('获取天气失败: $e');
      return null;
    }
  }

  /// 获取当前位置的天气
  Future<Map<String, dynamic>?> getCurrentWeather() async {
    // 如果未配置API Key，直接返回模拟数据
    if (!_enableRealWeather || _amapKey == 'YOUR_AMAP_KEY') {
      debugPrint('未配置API Key，使用模拟天气数据');
      return getMockWeatherForUi();
    }
    
    debugPrint('开始获取真实天气数据（最长等待120秒）...');
    
    try {
      // 尝试获取位置（最长等待120秒）
      debugPrint('正在获取位置信息...');
      final position = await getCurrentLocation();
      
      if (position == null) {
        debugPrint('无法获取位置（可能是模拟器或权限未授予），120秒后使用模拟数据');
        // 等待一段时间后返回模拟数据
        await Future.delayed(const Duration(milliseconds: 500));
        return getMockWeatherForUi();
      }
      
      debugPrint('位置获取成功: ${position.latitude}, ${position.longitude}');
      debugPrint('正在调用高德天气API...');
      
      // 调用天气API（包含两次HTTP请求，每次最长60秒）
      final weather = await getWeather(
        latitude: position.latitude,
        longitude: position.longitude,
      );
      
      if (weather != null) {
        debugPrint('真实天气获取成功: ${weather['temperature']}°C ${weather['weather']}');
        return weather;
      } else {
        debugPrint('天气API返回空数据，使用模拟数据');
        return getMockWeatherForUi();
      }
    } catch (e, stackTrace) {
      debugPrint('获取真实天气失败: $e');
      debugPrint('错误堆栈: $stackTrace');
      debugPrint('使用模拟数据作为后备方案');
      return getMockWeatherForUi();
    }
  }

  /// 对外暴露的模拟天气（供 UI 超时/失败时快速回退使用）
  Map<String, dynamic> getMockWeatherForUi() {
    final now = DateTime.now();
    final hour = now.hour;
    
    // 根据时间返回不同的模拟天气
    String weather;
    int temperature;
    
    if (hour >= 6 && hour < 12) {
      weather = 'Sunny';
      temperature = 18 + (hour - 6);
    } else if (hour >= 12 && hour < 18) {
      weather = 'Cloudy';
      temperature = 22 + (hour - 12) ~/ 2;
    } else if (hour >= 18 && hour < 22) {
      weather = 'Clear';
      temperature = 22 - (hour - 18);
    } else {
      weather = 'Clear';
      temperature = 15;
    }
    
    return {
      'city': 'Current Location',
      'weather': weather,
      'temperature': temperature.toString(),
      'windDirection': 'SE',
      'windPower': '3',
      'humidity': '65',
      'reportTime': '${now.year}-${now.month.toString().padLeft(2, '0')}-${now.day.toString().padLeft(2, '0')} ${now.hour.toString().padLeft(2, '0')}:${now.minute.toString().padLeft(2, '0')}',
    };
  }
  
  /// 获取天气图标
  String getWeatherIcon(String weather) {
    final w = weather.toLowerCase();
    if (w.contains('晴') || w.contains('sunny') || w.contains('clear')) {
      return '☀️';
    } else if (w.contains('云') || w.contains('阴') || w.contains('cloud') || w.contains('overcast')) {
      return '☁️';
    } else if (w.contains('雨') || w.contains('rain')) {
      return '🌧️';
    } else if (w.contains('雪') || w.contains('snow')) {
      return '❄️';
    } else if (w.contains('雾') || w.contains('霾') || w.contains('fog') || w.contains('haze')) {
      return '🌫️';
    } else if (w.contains('风') || w.contains('wind')) {
      return '💨';
    } else {
      return '🌤️';
    }
  }
}
