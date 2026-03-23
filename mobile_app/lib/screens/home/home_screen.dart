import 'dart:io' show File, Platform;
import 'dart:ui';

import 'package:image_picker/image_picker.dart';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/cupertino.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_constants.dart';
import '../../l10n/app_localizations.dart';
import '../../providers/language_provider.dart';
import '../../providers/token_provider.dart';
import '../../providers/ui_settings_provider.dart';
import '../../providers/user_provider.dart';
import '../../services/api_service.dart';
import '../../services/weather_service.dart';
import '../../widgets/liquid_glass.dart';

/// 首页
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, this.extra});

  final Object? extra;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final WeatherService _weatherService = WeatherService();
  final ScrollController _scrollController = ScrollController();
  Map<String, dynamic>? _weatherData;
  bool _isLoadingWeather = false;
  double _scrollOffset = 0;
  int _todayCalories = 0;
  int _calorieGoal = 2000;

  bool get _isPerformanceMode => !kIsWeb && Platform.isAndroid;

  @override
  void initState() {
    super.initState();
    if (!_isPerformanceMode) {
      _scrollController.addListener(_onScroll);
    }
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      debugPrint('HomeScreen performance mode: $_isPerformanceMode');
      _loadData();
      _loadWeather();
    });
  }

  void _onScroll() {
    if (!mounted) return;
    if (_isPerformanceMode) return;
    final nextOffset =
        _scrollController.hasClients ? _scrollController.offset : 0.0;
    if ((nextOffset - _scrollOffset).abs() < 4) return;
    setState(() {
      _scrollOffset = nextOffset;
    });
  }

  @override
  void dispose() {
    if (!_isPerformanceMode) {
      _scrollController.removeListener(_onScroll);
    }
    _scrollController.dispose();
    super.dispose();
  }

  Future<void> _loadData() async {
    final userProvider = context.read<UserProvider>();
    final tokenProvider = context.read<TokenProvider>();
    await Future.wait([
      userProvider.loadProfile(),
      tokenProvider.loadBalance(),
      _loadCalories(),
    ]);
  }

  Future<void> _loadCalories() async {
    try {
      final result = await ApiService().getTodayCalories();
      if (result != null && mounted) {
        setState(() {
          _todayCalories = (result['total_calories'] as num?)?.toInt() ?? 0;
          _calorieGoal = (result['target_calories'] as num?)?.toInt() ?? 2000;
        });
      }
    } catch (_) {}
  }

  Future<void> _handleRefresh() async {
    await Future.wait([
      _loadData(),
      _loadWeather(),
    ]);
  }

  Future<void> _loadWeather() async {
    if (!mounted) return;
    setState(() {
      _isLoadingWeather = true;
    });

    try {
      final weather = await _weatherService
          .getCurrentWeather()
          .timeout(const Duration(seconds: 8), onTimeout: () => null);
      if (!mounted) return;
      setState(() {
        _weatherData = weather;
        _isLoadingWeather = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _isLoadingWeather = false;
      });
    }
  }

  String _getGreeting(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final hour = DateTime.now().hour;
    if (hour < 6) return l10n.greetingLateNight;
    if (hour < 12) return l10n.greetingMorning;
    if (hour < 14) return l10n.greetingNoon;
    if (hour < 18) return l10n.greetingAfternoon;
    if (hour < 22) return l10n.greetingEvening;
    return l10n.greetingLateNight;
  }

  bool _isZh(BuildContext context) {
    return Localizations.localeOf(context).languageCode == 'zh';
  }

  String _textByLocale(BuildContext context, String zh, String en) {
    return _isZh(context) ? zh : en;
  }

  String _formatDateText(BuildContext context) {
    final now = DateTime.now();
    final mm = now.month.toString().padLeft(2, '0');
    final dd = now.day.toString().padLeft(2, '0');
    if (_isZh(context)) {
      return '${now.year}年$mm月$dd日';
    }
    return '${now.year}-$mm-$dd';
  }

  @override
  Widget build(BuildContext context) {
    final userProvider = context.watch<UserProvider>();
    final tokenProvider = context.watch<TokenProvider>();
    final languageProvider = context.watch<LanguageProvider>();
    final uiSettings = context.watch<UiSettingsProvider>();
    final profile = userProvider.profile;

    final baseTheme = Theme.of(context);
    final songtiTheme = baseTheme.copyWith(
      textTheme: baseTheme.textTheme.apply(fontFamily: 'SimSun'),
    );

    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Theme(
        data: songtiTheme,
        child: Stack(
          fit: StackFit.expand,
          children: [
            Positioned.fill(
              child: _buildBackgroundLayer(uiSettings),
            ),
            if (!_isPerformanceMode)
              Positioned.fill(child: _buildFloatingOrbs()),
            Positioned.fill(
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [
                      Colors.white.withValues(alpha: 0.15),
                      Colors.black.withValues(alpha: 0.2),
                    ],
                  ),
                ),
              ),
            ),
            SafeArea(
              child: RefreshIndicator(
                onRefresh: _handleRefresh,
                child: CustomScrollView(
                  controller: _scrollController,
                  physics: const AlwaysScrollableScrollPhysics(),
                  slivers: [
                    SliverPadding(
                      padding: const EdgeInsets.fromLTRB(14, 10, 14, 0),
                      sliver: SliverToBoxAdapter(
                        child: Column(
                          children: [
                            _buildStatusStrip(
                              context,
                              profile: profile,
                              tokenBalance: tokenProvider.balance,
                              languageProvider: languageProvider,
                            ),
                            const SizedBox(height: 14),
                            _buildHeroGlass(context),
                            const SizedBox(height: 16),
                            _buildServiceCards(context),
                          ],
                        ),
                      ),
                    ),
                    SliverFillRemaining(
                      hasScrollBody: false,
                      child: Padding(
                        padding: const EdgeInsets.fromLTRB(14, 18, 14, 16),
                        child: Column(
                          children: [
                            const Spacer(),
                            _buildDock(context),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildStatusStrip(
    BuildContext context, {
    required dynamic profile,
    required int tokenBalance,
    required LanguageProvider languageProvider,
  }) {
    final l10n = AppLocalizations.of(context)!;
    final displayName = profile?.nickname ?? profile?.username ?? l10n.user;
    final weather =
        _weatherData?['weather'] ?? _textByLocale(context, '天气', 'Weather');
    final temperature = _weatherData?['temperature']?.toString() ?? '--';

    return _buildGlassCard(
      context,
      borderRadius: 24,
      padding: const EdgeInsets.fromLTRB(14, 10, 10, 10),
      child: Row(
        children: [
          GestureDetector(
            onTap: () => context.push('/user'),
            child: CircleAvatar(
              radius: 22,
              backgroundColor: Colors.white.withValues(alpha: 0.58),
              backgroundImage:
                  profile?.avatarUrl != null && profile!.avatarUrl!.isNotEmpty
                      ? CachedNetworkImageProvider(
                          ApiConstants.staticBaseUrl + profile.avatarUrl!)
                      : null,
              child: profile?.avatarUrl == null || profile!.avatarUrl!.isEmpty
                  ? Text(
                      displayName.toString().substring(0, 1).toUpperCase(),
                      style: const TextStyle(
                        color: Color(0xFF1C1C1E),
                        fontWeight: FontWeight.w700,
                      ),
                    )
                  : null,
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _formatDateText(context),
                  style: const TextStyle(
                    color: Color(0xFF1C1C1E),
                    fontSize: 11,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  l10n.hello(displayName),
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    color: Color(0xFF1C1C1E),
                    fontSize: 18,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
          _buildMiniGlassTag(
            child: Row(
              children: [
                if (_isLoadingWeather)
                  const SizedBox(
                    width: 12,
                    height: 12,
                    child: CircularProgressIndicator(
                      strokeWidth: 1.8,
                      color: Colors.white,
                    ),
                  )
                else
                  Text(
                    _weatherService.getWeatherIcon(weather),
                    style: const TextStyle(fontSize: 14),
                  ),
                const SizedBox(width: 4),
                Text(
                  '$temperature°',
                  style: const TextStyle(
                    color: Color(0xFF1C1C1E),
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 6),
          _buildMiniGlassTag(
            child: Row(
              children: [
                const Icon(CupertinoIcons.bolt_fill,
                    color: Colors.amberAccent, size: 14),
                const SizedBox(width: 4),
                Text(
                  '$tokenBalance',
                  style: const TextStyle(
                    color: Color(0xFF1C1C1E),
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
          IconButton(
            onPressed: () => _showLanguageDialog(context),
            icon: Icon(
              languageProvider.isChineseLanguage
                  ? CupertinoIcons.globe
                  : CupertinoIcons.textformat,
              color: const Color(0xFF1C1C1E),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildHeroGlass(BuildContext context) {
    return _buildGlassCard(
      context,
      borderRadius: 28,
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 16),
      child: Column(
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  _textByLocale(context, '智能主页', 'Smart Home'),
                  style: const TextStyle(
                    color: Color(0xFF1C1C1E),
                    fontSize: 22,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              _buildMiniGlassTag(
                child: Text(
                  _getGreeting(context),
                  style:
                      const TextStyle(color: Color(0xFF1C1C1E), fontSize: 12),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          InkWell(
            onTap: () {
              final l10n = AppLocalizations.of(context)!;
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(content: Text(l10n.searching)),
              );
            },
            borderRadius: BorderRadius.circular(100),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(100),
                color: Colors.white.withValues(alpha: 0.25),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.45),
                  width: 0.6,
                ),
              ),
              child: Row(
                children: [
                  const Icon(CupertinoIcons.search, color: Color(0xFF1C1C1E)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _textByLocale(context, '搜索服务、景点、餐厅',
                          'Search services, spots, restaurants'),
                      style: const TextStyle(
                          color: Color(0xFF1C1C1E), fontSize: 15),
                    ),
                  ),
                  const Icon(CupertinoIcons.qrcode_viewfinder,
                      color: Color(0xFF1C1C1E)),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildServiceCards(BuildContext context) {
    return Column(
      children: [
        SizedBox(
          height: 176,
          child: Row(
            children: [
              Expanded(flex: 3, child: _buildDiningCard(context)),
              const SizedBox(width: 10),
              Expanded(flex: 2, child: _buildCalorieCard(context)),
            ],
          ),
        ),
        const SizedBox(height: 10),
        SizedBox(
          height: 150,
          child: _buildTravelCard(context),
        ),
        const SizedBox(height: 10),
        _buildMoreServicesCard(context),
      ],
    );
  }

  Widget _buildBackgroundLayer(UiSettingsProvider uiSettings) {
    final hasCustomImage =
        !kIsWeb && uiSettings.bgType == 'image' && uiSettings.bgValue.isNotEmpty;
    if (hasCustomImage) {
      final imageFile = File(uiSettings.bgValue);
      if (imageFile.existsSync()) {
        final image = Image.file(
          imageFile,
          fit: BoxFit.cover,
          errorBuilder: (context, _, __) => _buildDefaultNetworkBackground(),
        );
        if (_isPerformanceMode) {
          return image;
        }
        return Transform.translate(
          offset: Offset(0, -_scrollOffset * 0.12),
          child: image,
        );
      }
    }
    return _buildDefaultNetworkBackground();
  }

  Widget _buildDefaultNetworkBackground() {
    final image = CachedNetworkImage(
      imageUrl:
          'https://images.pexels.com/photos/1174732/pexels-photo-1174732.jpeg?auto=compress&cs=tinysrgb&w=1800',
      fit: BoxFit.cover,
      errorWidget: (context, _, __) => Image.network(
        'https://picsum.photos/1800/1200?blur=1',
        fit: BoxFit.cover,
      ),
    );
    if (_isPerformanceMode) {
      return image;
    }
    return Transform.translate(
      offset: Offset(0, -_scrollOffset * 0.12),
      child: image,
    );
  }

  Widget _buildDiningCard(BuildContext context) {
    final hour = DateTime.now().hour;
    late String message;
    late String emoji;
    if (hour >= 21 || hour < 6) {
      message = _textByLocale(
          context, '夜深了，\n来点健康夜宵？', 'Late night,\nhealthy snack?');
      emoji = '🍔';
    } else if (hour < 10) {
      message = _textByLocale(
          context, '早安，\n来份营养早餐？', 'Good morning,\nhealthy breakfast?');
      emoji = '🥐';
    } else if (hour < 14) {
      message =
          _textByLocale(context, '午餐时间，\n吃点什么好？', 'Lunch time,\nwhat to eat?');
      emoji = '🍜';
    } else if (hour < 17) {
      message = _textByLocale(
          context, '下午茶时间，\n来杯饮品？', 'Tea time,\na drink perhaps?');
      emoji = '☕';
    } else {
      message = _textByLocale(
          context, '晚餐时间，\n想吃什么？', "Dinner time,\nwhat's for dinner?");
      emoji = '🍲';
    }

    return GestureDetector(
      onTap: () => context.push('/dining'),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(22),
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFFF6B8A), Color(0xFFC858CC)],
            ),
            borderRadius: BorderRadius.circular(22),
          ),
          child: SizedBox.expand(
            child: Stack(
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _textByLocale(context, '🍽  餐饮助手', '🍽  Dining'),
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.85),
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 10),
                    Text(
                      message,
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                        height: 1.3,
                      ),
                    ),
                    const Spacer(),
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 14, vertical: 7),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.22),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: Text(
                        _textByLocale(context, '查看推荐', 'Explore'),
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
                Positioned(
                  right: -4,
                  bottom: -4,
                  child: Text(emoji, style: const TextStyle(fontSize: 52)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildCalorieCard(BuildContext context) {
    final progress = _calorieGoal > 0
        ? (_todayCalories / _calorieGoal).clamp(0.0, 1.0)
        : 0.0;

    return GestureDetector(
      onTap: () => context.push('/dining/calculator'),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(22),
          color: const Color(0xFF1A1B2E).withValues(alpha: 0.88),
          border: Border.all(
            color: Colors.white.withValues(alpha: 0.08),
            width: 0.6,
          ),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              _textByLocale(context, '🔥 今日消耗', '🔥 Calories'),
              style: TextStyle(
                color: Colors.white.withValues(alpha: 0.80),
                fontSize: 13,
                fontWeight: FontWeight.w600,
              ),
            ),
            const Spacer(),
            Center(
              child: SizedBox(
                width: 88,
                height: 88,
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    SizedBox.expand(
                      child: CircularProgressIndicator(
                        value: progress,
                        strokeWidth: 7,
                        strokeCap: StrokeCap.round,
                        backgroundColor: Colors.white.withValues(alpha: 0.10),
                        valueColor: const AlwaysStoppedAnimation<Color>(
                          Color(0xFF4CD964),
                        ),
                      ),
                    ),
                    Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          '$_todayCalories',
                          style: const TextStyle(
                            color: Colors.white,
                            fontSize: 26,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                        Text(
                          _textByLocale(context, '千卡', 'kcal'),
                          style: TextStyle(
                            color: Colors.white.withValues(alpha: 0.55),
                            fontSize: 11,
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ),
            const Spacer(),
          ],
        ),
      ),
    );
  }

  Widget _buildTravelCard(BuildContext context) {
    final hour = DateTime.now().hour;
    late String title;
    late String subtitle;
    if (hour >= 7 && hour < 9) {
      title = _textByLocale(context, '早高峰路况', 'Morning rush');
      subtitle = _textByLocale(context, '注意避开拥堵路段', 'Avoid congested routes');
    } else if (hour >= 17 && hour < 19) {
      title = _textByLocale(context, '晚高峰路况', 'Evening rush');
      subtitle = _textByLocale(context, '预计 25 分钟到家', 'Est. 25 min home');
    } else {
      title = _textByLocale(context, '实时路况畅通', 'Roads clear');
      subtitle = _textByLocale(context, '适合出行', 'Good time to travel');
    }

    return GestureDetector(
      onTap: () => context.push('/travel'),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(22),
        child: Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF667EEA), Color(0xFF64D2FF)],
            ),
            borderRadius: BorderRadius.circular(22),
          ),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      _textByLocale(context, '🚗  出行助手', '🚗  Travel'),
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.85),
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    const SizedBox(height: 10),
                    Text(
                      title,
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 20,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      subtitle,
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.80),
                        fontSize: 14,
                      ),
                    ),
                    const Spacer(),
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 14, vertical: 7),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.22),
                        borderRadius: BorderRadius.circular(20),
                      ),
                      child: Text(
                        _textByLocale(context, '一键导航', 'Navigate'),
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const Text('🚗', style: TextStyle(fontSize: 56)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMoreServicesCard(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(22),
        color: const Color(0xFF1A1B2E).withValues(alpha: 0.88),
        border: Border.all(
          color: Colors.white.withValues(alpha: 0.08),
          width: 0.6,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _textByLocale(context, '更多服务', 'Services'),
            style: TextStyle(
              color: Colors.white.withValues(alpha: 0.80),
              fontSize: 13,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 14),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              _miniServiceIcon(
                icon: Icons.location_on_rounded,
                label: _textByLocale(context, '附近', 'Nearby'),
                color: const Color(0xFF007AFF),
                onTap: () => context.push('/restaurant'),
              ),
              _miniServiceIcon(
                icon: Icons.monitor_heart_rounded,
                label: _textByLocale(context, '档案', 'Health'),
                color: const Color(0xFFFF3B30),
                onTap: () => context.push('/user/health'),
              ),
              _miniServiceIcon(
                icon: Icons.emergency_rounded,
                label: _textByLocale(context, '紧急', 'SOS'),
                color: const Color(0xFFFF9500),
                onTap: () => context.push('/emergency'),
              ),
              _miniServiceIcon(
                icon: Icons.alt_route_rounded,
                label: _textByLocale(context, '路线', 'Route'),
                color: const Color(0xFF5856D6),
                onTap: () => context.push('/route'),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _miniServiceIcon({
    required IconData icon,
    required String label,
    required Color color,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 42,
            height: 42,
            decoration: BoxDecoration(
              color: color,
              borderRadius: BorderRadius.circular(11),
            ),
            child: Icon(icon, color: Colors.white, size: 21),
          ),
          const SizedBox(height: 5),
          Text(
            label,
            style: TextStyle(
              color: Colors.white.withValues(alpha: 0.70),
              fontSize: 10.5,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildDock(BuildContext context) {
    final isPhone = MediaQuery.of(context).size.width < 700;
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    const accentColor = Color(0xFF007AFF);
    const selectedIdx = 0;

    final labels = [
      _textByLocale(context, '主页', 'Home'),
      _textByLocale(context, '个人', 'Profile'),
      _textByLocale(context, '设置', 'Settings'),
    ];
    const icons = [
      Icons.home_rounded,
      Icons.person_rounded,
      Icons.settings_rounded,
    ];
    final actions = <VoidCallback>[
      () {},
      () => context.push('/user'),
      () => _showLanguageDialog(context),
    ];

    return LiquidGlassCard(
      borderRadius: isPhone ? 28 : 32,
      fillOpacity: cardOpacity * 0.85,
      enableBlur: !_isPerformanceMode,
      padding: EdgeInsets.symmetric(
        horizontal: isPhone ? 4 : 8,
        vertical: isPhone ? 4 : 6,
      ),
      child: Row(
        children: List.generate(3, (i) {
          final isSelected = i == selectedIdx;
          return Expanded(
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: actions[i],
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 260),
                curve: Curves.easeOutCubic,
                margin: const EdgeInsets.symmetric(horizontal: 3),
                padding: EdgeInsets.symmetric(vertical: isPhone ? 10 : 12),
                decoration: BoxDecoration(
                  color: isSelected
                      ? Colors.white.withValues(alpha: 0.50)
                      : Colors.transparent,
                  borderRadius: BorderRadius.circular(22),
                  border: isSelected
                      ? Border.all(
                          color: Colors.white.withValues(alpha: 0.45),
                          width: 0.6,
                        )
                      : null,
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      icons[i],
                      size: isPhone ? 22 : 24,
                      color: isSelected ? accentColor : const Color(0xFF8E8E93),
                    ),
                    const SizedBox(height: 3),
                    Text(
                      labels[i],
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: isPhone ? 10 : 11,
                        fontWeight:
                            isSelected ? FontWeight.w600 : FontWeight.w500,
                        color:
                            isSelected ? accentColor : const Color(0xFF8E8E93),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        }),
      ),
    );
  }

  Widget _buildFloatingOrbs() {
    final hasImage = context.read<UiSettingsProvider>().hasCustomBackground;
    if (!hasImage) return const SizedBox.shrink();
    return IgnorePointer(
      child: Stack(
        children: [
          Positioned(
            top: 120,
            right: 40,
            child: _orb(const Color(0xFFA8DEFF), 100),
          ),
          Positioned(
            top: 320,
            left: 20,
            child: _orb(const Color(0xFFFFCDD6), 80),
          ),
          Positioned(
            bottom: 240,
            right: 16,
            child: _orb(const Color(0xFFC5FFD9), 90),
          ),
          Positioned(
            bottom: 130,
            left: 36,
            child: _orb(const Color(0xFFFFE8B2), 70),
          ),
        ],
      ),
    );
  }

  Widget _orb(Color color, double size) {
    return ImageFiltered(
      imageFilter: ImageFilter.blur(sigmaX: 32, sigmaY: 32),
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.30),
          shape: BoxShape.circle,
        ),
      ),
    );
  }

  Widget _buildMiniGlassTag({required Widget child}) {
    return Padding(
      padding: const EdgeInsets.only(left: 4),
      child: LiquidGlassPill(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
        child: child,
      ),
    );
  }

  Widget _buildGlassCard(
    BuildContext context, {
    required Widget child,
    EdgeInsetsGeometry? padding,
    double borderRadius = 22,
  }) {
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return LiquidGlassCard(
      borderRadius: borderRadius,
      fillOpacity: cardOpacity,
      enableBlur: !_isPerformanceMode,
      padding: padding,
      child: child,
    );
  }

  void _showLanguageDialog(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final languageProvider = context.read<LanguageProvider>();
    final uiSettingsProvider = context.read<UiSettingsProvider>();

    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (BuildContext context) {
        return _buildGlassCard(
          context,
          borderRadius: 24,
          padding: const EdgeInsets.fromLTRB(16, 14, 16, 24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                l10n.languageSettings,
                style: const TextStyle(
                  color: Color(0xFF1C1C1E),
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 12),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(l10n.chinese,
                    style: const TextStyle(color: Color(0xFF1C1C1E))),
                trailing: languageProvider.locale.languageCode == 'zh'
                    ? const Icon(CupertinoIcons.check_mark_circled_solid,
                        color: Color(0xFF007AFF))
                    : const SizedBox.shrink(),
                onTap: () {
                  languageProvider.setChineseLanguage();
                  Navigator.pop(context);
                },
              ),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(l10n.english,
                    style: const TextStyle(color: Color(0xFF1C1C1E))),
                trailing: languageProvider.locale.languageCode == 'en'
                    ? const Icon(CupertinoIcons.check_mark_circled_solid,
                        color: Color(0xFF007AFF))
                    : const SizedBox.shrink(),
                onTap: () {
                  languageProvider.setEnglishLanguage();
                  Navigator.pop(context);
                },
              ),
              const SizedBox(height: 8),
              Text(
                _textByLocale(context, '功能卡透明度', 'Card Transparency'),
                style: const TextStyle(
                  color: Color(0xFF636366),
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 6),
              StatefulBuilder(
                builder: (context, setModalState) {
                  var sliderValue = uiSettingsProvider.cardOpacity;
                  return Row(
                    children: [
                      const Icon(CupertinoIcons.layers_alt,
                          color: Color(0xFF636366), size: 18),
                      Expanded(
                        child: Slider(
                          value: sliderValue,
                          min: 0.00,
                          max: 0.90,
                          divisions: 18,
                          activeColor: const Color(0xFF007AFF),
                          inactiveColor: const Color(0xFFC6C6C8),
                          label: '${(sliderValue * 100).round()}%',
                          onChanged: (v) {
                            setModalState(() {
                              sliderValue = v;
                            });
                            uiSettingsProvider.setCardOpacity(v);
                          },
                        ),
                      ),
                      Text(
                        '${(uiSettingsProvider.cardOpacity * 100).round()}%',
                        style: const TextStyle(
                            color: Color(0xFF1C1C1E),
                            fontWeight: FontWeight.w700),
                      ),
                    ],
                  );
                },
              ),
              const SizedBox(height: 14),
              Text(
                _textByLocale(context, '背景设置', 'Background'),
                style: const TextStyle(
                  color: Color(0xFF636366),
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: () async {
                        final picker = ImagePicker();
                        final image = await picker.pickImage(
                          source: ImageSource.gallery,
                          maxWidth: 1920,
                          maxHeight: 1920,
                          imageQuality: 85,
                        );
                        if (image != null) {
                          await uiSettingsProvider
                              .setBackgroundImage(image);
                          if (context.mounted) Navigator.pop(context);
                        }
                      },
                      icon: const Icon(CupertinoIcons.photo, size: 16),
                      label: Text(_textByLocale(context, '选择图片', 'Pick Photo')),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: const Color(0xFF007AFF),
                        side: const BorderSide(
                            color: Color(0xFF007AFF), width: 0.8),
                        shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(12)),
                        padding: const EdgeInsets.symmetric(vertical: 10),
                      ),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: OutlinedButton.icon(
                      onPressed: uiSettingsProvider.hasCustomBackground
                          ? () async {
                              await uiSettingsProvider.resetBackground();
                              if (context.mounted) Navigator.pop(context);
                            }
                          : null,
                      icon: const Icon(CupertinoIcons.arrow_counterclockwise,
                          size: 16),
                      label: Text(_textByLocale(context, '恢复默认', 'Reset')),
                      style: OutlinedButton.styleFrom(
                        foregroundColor: const Color(0xFF636366),
                        disabledForegroundColor: const Color(0xFFC6C6C8),
                        side: BorderSide(
                          color: uiSettingsProvider.hasCustomBackground
                              ? const Color(0xFF636366)
                              : const Color(0xFFC6C6C8),
                          width: 0.8,
                        ),
                        shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(12)),
                        padding: const EdgeInsets.symmetric(vertical: 10),
                      ),
                    ),
                  ),
                ],
              ),
            ],
          ),
        );
      },
    );
  }
}
