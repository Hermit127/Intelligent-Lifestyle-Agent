import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';
import 'package:cached_network_image/cached_network_image.dart';

import '../../providers/user_provider.dart';
import '../../providers/token_provider.dart';
import '../../providers/language_provider.dart';
import '../../l10n/app_localizations.dart';
import '../../services/weather_service.dart';
import '../../core/constants/api_constants.dart';

/// 首页
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, this.extra});

  final Object? extra;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final WeatherService _weatherService = WeatherService();
  Map<String, dynamic>? _weatherData;
  bool _isLoadingWeather = false;
  
  @override
  void initState() {
    super.initState();
    _loadData();
    _loadWeather();
  }
  
  Future<void> _loadData() async {
    final userProvider = context.read<UserProvider>();
    final tokenProvider = context.read<TokenProvider>();
    
    await Future.wait([
      userProvider.loadProfile(),
      tokenProvider.loadBalance(),
    ]);
  }
  
  Future<void> _loadWeather() async {
    setState(() {
      _isLoadingWeather = true;
    });
    
    try {
      debugPrint('开始加载天气数据...');
      final weather = await _weatherService.getCurrentWeather();
      debugPrint('天气数据加载完成: $weather');
      
      if (mounted) {
        setState(() {
          _weatherData = weather;
          _isLoadingWeather = false;
        });
        
        if (weather != null) {
          debugPrint('天气显示成功: ${weather['temperature']}°C ${weather['weather']}');
        } else {
          debugPrint('天气数据为空');
        }
      }
    } catch (e, stackTrace) {
      debugPrint('加载天气失败: $e');
      debugPrint('堆栈跟踪: $stackTrace');
      if (mounted) {
        setState(() {
          _isLoadingWeather = false;
        });
      }
    }
  }
  
  String _getGreeting(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final hour = DateTime.now().hour;
    if (hour < 6) {
      return l10n.greetingLateNight;
    } else if (hour < 12) {
      return l10n.greetingMorning;
    } else if (hour < 14) {
      return l10n.greetingNoon;
    } else if (hour < 18) {
      return l10n.greetingAfternoon;
    } else if (hour < 22) {
      return l10n.greetingEvening;
    } else {
      return l10n.greetingLateNight;
    }
  }
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.watch<UserProvider>();
    final tokenProvider = context.watch<TokenProvider>();
    final languageProvider = context.watch<LanguageProvider>();
    final profile = userProvider.profile;
    
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            Icon(Icons.auto_awesome, color: Theme.of(context).primaryColor, size: 24),
            const SizedBox(width: 8),
            Text(l10n.intelligentLifestyleAssistant),
          ],
        ),
        actions: [
          // 语言切换按钮
          IconButton(
            icon: Icon(
              languageProvider.isChineseLanguage 
                ? Icons.language 
                : Icons.translate,
              size: 24,
            ),
            tooltip: l10n.switchLanguage,
            onPressed: () => _showLanguageDialog(context),
          ),
          // Token 余额显示
          Container(
            margin: const EdgeInsets.only(right: 16),
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            decoration: BoxDecoration(
              color: Colors.amber.withOpacity(0.15),
              borderRadius: BorderRadius.circular(20),
              border: Border.all(
                color: Colors.amber.withOpacity(0.3),
                width: 1.5,
              ),
            ),
            child: Row(
              children: [
                const Icon(Icons.bolt, size: 20, color: Colors.amber),
                const SizedBox(width: 4),
                Text(
                  '${tokenProvider.balance}',
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                    color: Colors.amber,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _loadData,
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // 欢迎卡片
              Container(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      Theme.of(context).primaryColor,
                      Theme.of(context).primaryColor.withOpacity(0.8),
                    ],
                  ),
                  borderRadius: BorderRadius.circular(20),
                  boxShadow: [
                    BoxShadow(
                      color: Theme.of(context).primaryColor.withOpacity(0.3),
                      blurRadius: 12,
                      offset: const Offset(0, 6),
                    ),
                  ],
                ),
                padding: const EdgeInsets.all(24),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.center,
                  children: [
                    GestureDetector(
                      onTap: () => context.push('/user'),
                      child: CircleAvatar(
                        radius: 32,
                        backgroundColor: Colors.white.withOpacity(0.2),
                        backgroundImage: profile?.avatarUrl != null && profile!.avatarUrl!.isNotEmpty
                            ? CachedNetworkImageProvider(ApiConstants.staticBaseUrl + profile.avatarUrl!)
                            : null,
                        child: profile?.avatarUrl == null || profile!.avatarUrl!.isEmpty
                            ? Text(
                                profile?.nickname?.substring(0, 1).toUpperCase() ??
                                profile?.username.substring(0, 1).toUpperCase() ??
                                'U',
                                style: const TextStyle(
                                  fontSize: 28,
                                  fontWeight: FontWeight.bold,
                                  color: Colors.white,
                                ),
                              )
                            : null,
                      ),
                    ),
                    const SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text(
                            l10n.hello(profile?.nickname ?? profile?.username ?? l10n.user),
                            style: const TextStyle(
                              fontSize: 22,
                              fontWeight: FontWeight.bold,
                              color: Colors.white,
                            ),
                            overflow: TextOverflow.ellipsis,
                            maxLines: 1,
                          ),
                          const SizedBox(height: 6),
                          Row(
                            children: [
                              Icon(
                                Icons.wb_sunny_outlined,
                                size: 16,
                                color: Colors.white.withOpacity(0.9),
                              ),
                              const SizedBox(width: 6),
                              Flexible(
                                child: Text(
                                  _getGreeting(context),
                                  style: TextStyle(
                                    color: Colors.white.withOpacity(0.9),
                                    fontSize: 15,
                                  ),
                                  overflow: TextOverflow.ellipsis,
                                  maxLines: 1,
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 12),
                    // 天气信息
                    _buildWeatherWidget(),
                  ],
                ),
              ),
              const SizedBox(height: 24),
              
              // 功能入口
              Text(
                l10n.coreFunctions,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 16),
              
              // 智能餐饮助手卡片
              _buildFeatureCard(
                context,
                title: l10n.intelligentDining,
                subtitle: l10n.intelligentDiningDesc,
                icon: Icons.restaurant_menu,
                color: Colors.orange,
                tokenCost: 10,
                onTap: () => context.push('/dining'),
              ),
              const SizedBox(height: 16),
              
              // 智能出行助手卡片
              _buildFeatureCard(
                context,
                title: l10n.intelligentTravel,
                subtitle: l10n.intelligentTravelDesc,
                icon: Icons.luggage,
                color: Colors.blue,
                tokenCost: 50,
                onTap: () => context.push('/travel'),
              ),
              const SizedBox(height: 24),
              
              // 快速工具
              Text(
                l10n.quickTools ?? '快速工具',
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 16),
              
              Row(
                children: [
                  Expanded(
                    child: _buildQuickActionCard(
                      context,
                      title: l10n.calorieCalculator,
                      icon: Icons.calculate,
                      color: Colors.green,
                      onTap: () => context.push('/dining/calculator'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _buildQuickActionCard(
                      context,
                      title: l10n.healthProfile,
                      icon: Icons.favorite,
                      color: Colors.red,
                      onTap: () => context.push('/user/health'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              
              // 地图服务
              Row(
                children: [
                  Expanded(
                    child: _buildQuickActionCard(
                      context,
                      title: l10n.nearbyRestaurants,
                      icon: Icons.restaurant,
                      color: Colors.orange,
                      onTap: () => context.push('/restaurant'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _buildQuickActionCard(
                      context,
                      title: l10n.emergencyServices,
                      icon: Icons.emergency,
                      color: Colors.red,
                      onTap: () => context.push('/emergency'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              
              // 快捷操作
              Row(
                children: [
                  Expanded(
                    child: _buildQuickActionCard(
                      context,
                      title: l10n.userCenter,
                      icon: Icons.person,
                      color: Colors.blue,
                      onTap: () => context.push('/user'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: _buildQuickActionCard(
                      context,
                      title: l10n.dailySignin,
                      icon: Icons.calendar_today,
                      color: Colors.purple,
                      onTap: _handleSignin,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
  
  Widget _buildFeatureCard(
    BuildContext context, {
    required String title,
    required String subtitle,
    required IconData icon,
    required Color color,
    required int tokenCost,
    required VoidCallback onTap,
  }) {
    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Row(
            children: [
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: color.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Icon(icon, size: 32, color: color),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      subtitle,
                      style: TextStyle(
                        color: Colors.grey.shade600,
                        fontSize: 14,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        const Icon(Icons.bolt, size: 16, color: Colors.amber),
                        const SizedBox(width: 4),
                        Text(
                          AppLocalizations.of(context)!.tokensPerUse(tokenCost),
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              const Icon(Icons.arrow_forward_ios, size: 20),
            ],
          ),
        ),
      ),
    );
  }
  
  Widget _buildQuickActionCard(
    BuildContext context, {
    required String title,
    required IconData icon,
    Color? color,
    required VoidCallback onTap,
  }) {
    final cardColor = color ?? Theme.of(context).primaryColor;
    
    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(16),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              Icon(icon, size: 32, color: cardColor),
              const SizedBox(height: 8),
              Text(
                title,
                style: const TextStyle(fontWeight: FontWeight.bold),
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      ),
    );
  }
  
  Future<void> _handleSignin() async {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.read<UserProvider>();
    final result = await userProvider.dailySignin();
    
    if (mounted) {
      if (result != null && result['success'] == true) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              l10n.signinSuccess(result['tokens_gained'], result['streak']),
            ),
          ),
        );
        // 刷新 Token 余额
        context.read<TokenProvider>().loadBalance();
      } else {
        // 重复签到等失败情况：始终使用本地化文案
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.alreadySignedIn)),
        );
      }
    }
  }
  
  /// 构建天气组件
  Widget _buildWeatherWidget() {
    final l10n = AppLocalizations.of(context)!;
    if (_isLoadingWeather) {
      return Container(
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
          color: Colors.white.withOpacity(0.25),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: Colors.white.withOpacity(0.3),
            width: 1,
          ),
        ),
        child: const SizedBox(
          width: 16,
          height: 16,
          child: CircularProgressIndicator(
            strokeWidth: 2,
            valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
          ),
        ),
      );
    }
    
    if (_weatherData == null) {
      return GestureDetector(
        onTap: _loadWeather,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
          decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.25),
            borderRadius: BorderRadius.circular(12),
            border: Border.all(
              color: Colors.white.withOpacity(0.3),
              width: 1,
            ),
          ),
          child: Icon(
            Icons.refresh,
            size: 20,
            color: Colors.white.withOpacity(0.95),
          ),
        ),
      );
    }
    
    final weather = _weatherData!['weather'] ?? l10n.unknown;
    final temperature = _weatherData!['temperature'] ?? '--';
    final weatherIcon = _weatherService.getWeatherIcon(weather);
    
    return GestureDetector(
      onTap: () {
        _showWeatherDetail(context);
      },
      child: Container(
        constraints: const BoxConstraints(maxWidth: 100),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
        decoration: BoxDecoration(
          color: Colors.white.withOpacity(0.25),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(
            color: Colors.white.withOpacity(0.3),
            width: 1,
          ),
          boxShadow: [
            BoxShadow(
              color: Colors.black.withOpacity(0.1),
              blurRadius: 8,
              offset: const Offset(0, 2),
            ),
          ],
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Text(
              weatherIcon,
              style: const TextStyle(
                fontSize: 20,
                height: 1,
              ),
            ),
            const SizedBox(height: 4),
            Text(
              '$temperature°',
              style: const TextStyle(
                color: Colors.white,
                fontSize: 16,
                fontWeight: FontWeight.bold,
                height: 1,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              weather,
              style: TextStyle(
                color: Colors.white.withOpacity(0.9),
                fontSize: 10,
                height: 1,
              ),
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              textAlign: TextAlign.center,
            ),
          ],
        ),
      ),
    );
  }
  
  /// 显示天气详情
  void _showWeatherDetail(BuildContext context) {
    if (_weatherData == null) return;
    
    final l10n = AppLocalizations.of(context)!;
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: Row(
          children: [
            Text(_weatherService.getWeatherIcon(_weatherData!['weather'] ?? l10n.unknown)),
            const SizedBox(width: 8),
            Text('${_weatherData!['city']} ${l10n.weather}'),
          ],
        ),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildWeatherRow(l10n.weather, _weatherData!['weather'] ?? l10n.unknown),
            _buildWeatherRow(l10n.temperature, '${_weatherData!['temperature']}°C'),
            _buildWeatherRow(l10n.humidity, '${_weatherData!['humidity']}%'),
            _buildWeatherRow(l10n.windDirection, _weatherData!['windDirection'] ?? l10n.unknown),
            _buildWeatherRow(l10n.windPower, '${_weatherData!['windPower']}'),
            const SizedBox(height: 8),
            Text(
              '${l10n.updateTime}: ${_weatherData!['reportTime']}',
              style: TextStyle(
                fontSize: 12,
                color: Colors.grey.shade600,
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () {
              Navigator.pop(context);
              _loadWeather();
            },
            child: Text(l10n.refresh),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(l10n.close),
          ),
        ],
      ),
    );
  }
  
  Widget _buildWeatherRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Text(
            label,
            style: TextStyle(
              color: Colors.grey.shade600,
              fontSize: 14,
            ),
          ),
          Text(
            value,
            style: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }
  
  /// 显示语言切换对话框
  void _showLanguageDialog(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final languageProvider = context.read<LanguageProvider>();
    
    showDialog(
      context: context,
      builder: (BuildContext context) {
        return AlertDialog(
          title: Text(l10n.languageSettings),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              RadioListTile<String>(
                title: Text(l10n.chinese),
                value: 'zh',
                groupValue: languageProvider.locale.languageCode,
                onChanged: (value) {
                  languageProvider.setChineseLanguage();
                  Navigator.pop(context);
                },
              ),
              RadioListTile<String>(
                title: Text(l10n.english),
                value: 'en',
                groupValue: languageProvider.locale.languageCode,
                onChanged: (value) {
                  languageProvider.setEnglishLanguage();
                  Navigator.pop(context);
                },
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(context),
              child: Text(l10n.cancel),
            ),
          ],
        );
      },
    );
  }
}

