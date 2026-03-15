import 'dart:io' show Platform;
import 'dart:ui';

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
import '../../services/weather_service.dart';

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
    final nextOffset = _scrollController.hasClients ? _scrollController.offset : 0.0;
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
    ]);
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
    final profile = userProvider.profile;

    final baseTheme = Theme.of(context);
    final songtiTheme = baseTheme.copyWith(
      textTheme: baseTheme.textTheme.apply(fontFamily: 'SimSun'),
    );

    return Scaffold(
      body: Theme(
        data: songtiTheme,
        child: Stack(
          fit: StackFit.expand,
          children: [
            Positioned.fill(
              child: _isPerformanceMode
                  ? CachedNetworkImage(
                      imageUrl:
                          'https://images.pexels.com/photos/1174732/pexels-photo-1174732.jpeg?auto=compress&cs=tinysrgb&w=1800',
                      fit: BoxFit.cover,
                      errorWidget: (context, _, __) => Image.network(
                        'https://picsum.photos/1800/1200?blur=1',
                        fit: BoxFit.cover,
                      ),
                    )
                  : Transform.translate(
                      offset: Offset(0, -_scrollOffset * 0.12),
                      child: CachedNetworkImage(
                        imageUrl:
                            'https://images.pexels.com/photos/1174732/pexels-photo-1174732.jpeg?auto=compress&cs=tinysrgb&w=1800',
                        fit: BoxFit.cover,
                        errorWidget: (context, _, __) => Image.network(
                          'https://picsum.photos/1800/1200?blur=1',
                          fit: BoxFit.cover,
                        ),
                      ),
                    ),
            ),
            if (!_isPerformanceMode) Positioned.fill(child: _buildFloatingOrbs()),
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
                            const SizedBox(height: 20),
                            _buildSpringboard(context),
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
    final weather = _weatherData?['weather'] ?? _textByLocale(context, '天气', 'Weather');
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
              backgroundImage: profile?.avatarUrl != null && profile!.avatarUrl!.isNotEmpty
                  ? CachedNetworkImageProvider(ApiConstants.staticBaseUrl + profile.avatarUrl!)
                  : null,
              child: profile?.avatarUrl == null || profile!.avatarUrl!.isEmpty
                  ? Text(
                      displayName.toString().substring(0, 1).toUpperCase(),
                      style: const TextStyle(
                        color: Color(0xFF18212B),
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
                    color: Color(0xFF0F2B44),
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
                    color: Color(0xFF0F2B44),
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
                    color: Color(0xFF0F2B44),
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
                const Icon(CupertinoIcons.bolt_fill, color: Colors.amberAccent, size: 14),
                const SizedBox(width: 4),
                Text(
                  '$tokenBalance',
                  style: const TextStyle(
                    color: Color(0xFF0F2B44),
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
              languageProvider.isChineseLanguage ? CupertinoIcons.globe : CupertinoIcons.textformat,
              color: const Color(0xFF0F2B44),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildHeroGlass(BuildContext context) {
    return _buildGlassCard(
      context,
      borderRadius: 30,
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 16),
      child: Column(
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  _textByLocale(context, '智能主页', 'Smart Home'),
                  style: const TextStyle(
                    color: Color(0xFF0F2B44),
                    fontSize: 22,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              _buildMiniGlassTag(
                child: Text(
                  _getGreeting(context),
                  style: const TextStyle(color: Color(0xFF0F2B44), fontSize: 12),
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
            borderRadius: BorderRadius.circular(16),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(16),
                color: Colors.white.withValues(alpha: 0.28),
                border: Border.all(color: Colors.white.withValues(alpha: 0.52)),
              ),
              child: Row(
                children: [
                  const Icon(CupertinoIcons.search, color: Color(0xFF0F2B44)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      _textByLocale(context, '搜索服务、景点、餐厅', 'Search services, spots, restaurants'),
                      style: const TextStyle(color: Color(0xFF0F2B44), fontSize: 15),
                    ),
                  ),
                  const Icon(CupertinoIcons.qrcode_viewfinder, color: Color(0xFF0F2B44)),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSpringboard(BuildContext context) {
    final items = _buildMainShortcuts(context);
    const crossAxisCount = 4;

    return GridView.builder(
      itemCount: items.length,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
        crossAxisCount: crossAxisCount,
        mainAxisSpacing: 18,
        crossAxisSpacing: 10,
        childAspectRatio: 0.76,
      ),
      itemBuilder: (context, index) {
        final item = items[index];
        final yOffset = index.isEven ? -3.0 : 1.0;
        final iconItem = InkWell(
          onTap: item.onTap,
          borderRadius: BorderRadius.circular(18),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _buildIconTile(item, size: 60, iconSize: 29),
              const SizedBox(height: 7),
              Text(
                item.label,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  color: Colors.white,
                  fontSize: 12.5,
                  fontWeight: FontWeight.w700,
                  shadows: [
                    Shadow(color: Colors.black54, blurRadius: 3),
                  ],
                ),
              ),
            ],
          ),
        );

        if (_isPerformanceMode) {
          return Transform.translate(
            offset: Offset(0, yOffset),
            child: iconItem,
          );
        }

        return TweenAnimationBuilder<double>(
          duration: Duration(milliseconds: 360 + index * 35),
          tween: Tween(begin: 0, end: 1),
          builder: (context, value, child) {
            return Opacity(
              opacity: value,
              child: Transform.translate(
                offset: Offset(0, (12 * (1 - value)) + yOffset),
                child: child,
              ),
            );
          },
          child: iconItem,
        );
      },
    );
  }


  Widget _buildDock(BuildContext context) {
    final width = MediaQuery.of(context).size.width;
    final isPhone = width < 700;
    final dockIconSize = isPhone ? 52.0 : 56.0;
    final dockGlyphSize = isPhone ? 22.0 : 24.0;
    final dockItems = _buildDockShortcuts(context);
    return _buildGlassCard(
      context,
      borderRadius: 28,
      padding: EdgeInsets.symmetric(
        horizontal: isPhone ? 8 : 12,
        vertical: isPhone ? 7 : 9,
      ),
      child: SizedBox(
        height: isPhone ? 86 : 98,
        child: Row(
          mainAxisAlignment: MainAxisAlignment.spaceBetween,
          children: dockItems
              .map(
                (item) => Expanded(
                  child: InkWell(
                    onTap: item.onTap,
                    borderRadius: BorderRadius.circular(16),
                    child: Padding(
                      padding: EdgeInsets.symmetric(vertical: isPhone ? 2 : 4),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          _buildIconTile(item, size: dockIconSize, iconSize: dockGlyphSize),
                          SizedBox(height: isPhone ? 4 : 6),
                          Text(
                            item.label,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(
                              color: Colors.white,
                              fontSize: isPhone ? 10.5 : 11.5,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              )
              .toList(),
        ),
      ),
    );
  }

  Widget _buildIconTile(_HomeShortcut item, {double size = 58, double iconSize = 26}) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [item.startColor, item.endColor],
        ),
        border: Border.all(color: Colors.white.withValues(alpha: 0.86), width: 1.1),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.26),
            blurRadius: 20,
            offset: const Offset(0, 9),
          ),
        ],
      ),
      child: Stack(
        children: [
          Positioned(
            top: 4,
            left: 5,
            right: 5,
            child: Container(
              height: size * 0.38,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(16),
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [
                    Colors.white.withValues(alpha: 0.8),
                    Colors.white.withValues(alpha: 0.08),
                  ],
                ),
              ),
            ),
          ),
          Center(
            child: Icon(
              item.icon,
              color: Colors.white,
              size: iconSize,
              shadows: const [
                Shadow(color: Colors.black26, blurRadius: 6),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildFloatingOrbs() {
    return IgnorePointer(
      child: Stack(
        children: [
          Positioned(
            top: 110,
            right: 36,
            child: _orb(const Color(0xFF8CD6FF), 92),
          ),
          Positioned(
            top: 300,
            left: 24,
            child: _orb(const Color(0xFFFFB5C4), 74),
          ),
          Positioned(
            bottom: 220,
            right: 14,
            child: _orb(const Color(0xFFB9FFCF), 86),
          ),
          Positioned(
            bottom: 120,
            left: 40,
            child: _orb(const Color(0xFFFFE29E), 64),
          ),
        ],
      ),
    );
  }

  Widget _orb(Color color, double size) {
    return ImageFiltered(
      imageFilter: ImageFilter.blur(sigmaX: 24, sigmaY: 24),
      child: Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.45),
          shape: BoxShape.circle,
        ),
      ),
    );
  }

  Widget _buildMiniGlassTag({required Widget child}) {
    return Container(
      margin: const EdgeInsets.only(left: 4),
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
      decoration: BoxDecoration(
        color: Colors.white.withValues(alpha: 0.2),
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: Colors.white.withValues(alpha: 0.4)),
      ),
      child: child,
    );
  }

  Widget _buildGlassCard(
    BuildContext context, {
    required Widget child,
    EdgeInsetsGeometry? padding,
    double borderRadius = 20,
  }) {
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    if (_isPerformanceMode) {
      return Container(
        padding: padding,
        decoration: BoxDecoration(
          color: const Color(0xFFE5F1FA).withValues(alpha: cardOpacity),
          borderRadius: BorderRadius.circular(borderRadius),
          border: Border.all(
            color: Colors.white.withValues(alpha: (cardOpacity * 0.75).clamp(0.00, 0.62)),
            width: 1,
          ),
        ),
        child: child,
      );
    }

    final width = MediaQuery.of(context).size.width;
    final blur = width < 680 ? 14.0 : 18.0;
    return ClipRRect(
      borderRadius: BorderRadius.circular(borderRadius),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: blur, sigmaY: blur),
        child: Container(
          padding: padding,
          decoration: BoxDecoration(
            color: const Color(0xFFE5F1FA).withValues(alpha: cardOpacity),
            borderRadius: BorderRadius.circular(borderRadius),
            border: Border.all(
              color: Colors.white.withValues(alpha: (cardOpacity * 0.75).clamp(0.00, 0.62)),
              width: 1,
            ),
            boxShadow: [
              BoxShadow(
                color: Colors.black.withValues(alpha: 0.1),
                blurRadius: 16,
                offset: const Offset(0, 8),
              ),
            ],
          ),
          child: child,
        ),
      ),
    );
  }

  List<_HomeShortcut> _buildMainShortcuts(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    return [
      _HomeShortcut(
        icon: Icons.restaurant_menu,
        label: l10n.intelligentDining,
        startColor: const Color(0xFFFF9A3C),
        endColor: const Color(0xFFF4511E),
        iconToneStart: const Color(0xFFFFF3D5),
        iconToneEnd: const Color(0xFFFF6B2E),
        onTap: () => context.push('/dining'),
      ),
      _HomeShortcut(
        icon: Icons.flight_takeoff_rounded,
        label: l10n.intelligentTravel,
        startColor: const Color(0xFF42A5F5),
        endColor: const Color(0xFF1565C0),
        iconToneStart: const Color(0xFFE2F3FF),
        iconToneEnd: const Color(0xFF0B5CAD),
        onTap: () => context.push('/travel'),
      ),
      _HomeShortcut(
        icon: Icons.alt_route_rounded,
        label: l10n.routePlanning,
        startColor: const Color(0xFF3DDAD7),
        endColor: const Color(0xFF00796B),
        iconToneStart: const Color(0xFFE3FFF8),
        iconToneEnd: const Color(0xFF00A896),
        onTap: () => context.push('/route'),
      ),
      _HomeShortcut(
        icon: Icons.storefront_rounded,
        label: l10n.nearbyRestaurants,
        startColor: const Color(0xFFFF6E70),
        endColor: const Color(0xFFE53935),
        iconToneStart: const Color(0xFFFFECEC),
        iconToneEnd: const Color(0xFFCA1E1E),
        onTap: () => context.push('/restaurant'),
      ),
      _HomeShortcut(
        icon: Icons.local_fire_department_rounded,
        label: l10n.calorieCalculator,
        startColor: const Color(0xFF74D57E),
        endColor: const Color(0xFF43A047),
        iconToneStart: const Color(0xFFEFFFF1),
        iconToneEnd: const Color(0xFF2E7D32),
        onTap: () => context.push('/dining/calculator'),
      ),
      _HomeShortcut(
        icon: Icons.monitor_heart_rounded,
        label: l10n.healthProfile,
        startColor: const Color(0xFFF48FB1),
        endColor: const Color(0xFFD32F2F),
        iconToneStart: const Color(0xFFFFEEF5),
        iconToneEnd: const Color(0xFFC2185B),
        onTap: () => context.push('/user/health'),
      ),
      _HomeShortcut(
        icon: Icons.emergency_rounded,
        label: l10n.emergencyServices,
        startColor: const Color(0xFFFF8A80),
        endColor: const Color(0xFFD84315),
        iconToneStart: const Color(0xFFFFF0EA),
        iconToneEnd: const Color(0xFFBF360C),
        onTap: () => context.push('/emergency'),
      ),
      _HomeShortcut(
        icon: Icons.account_circle_rounded,
        label: l10n.userCenter,
        startColor: const Color(0xFF7986CB),
        endColor: const Color(0xFF3949AB),
        iconToneStart: const Color(0xFFE9ECFF),
        iconToneEnd: const Color(0xFF283593),
        onTap: () => context.push('/user'),
      ),
    ];
  }

  List<_HomeShortcut> _buildDockShortcuts(BuildContext context) {
    return [
      _HomeShortcut(
        icon: Icons.home_rounded,
        label: _textByLocale(context, '主页', 'Home'),
        startColor: const Color(0xFF7E57C2),
        endColor: const Color(0xFF5E35B1),
        iconToneStart: const Color(0xFFF2E7FF),
        iconToneEnd: const Color(0xFF4527A0),
        onTap: () {},
      ),
      _HomeShortcut(
        icon: Icons.keyboard_voice_rounded,
        label: _textByLocale(context, '语音', 'Voice'),
        startColor: const Color(0xFF29B6F6),
        endColor: const Color(0xFF0288D1),
        iconToneStart: const Color(0xFFE3F5FF),
        iconToneEnd: const Color(0xFF0069A7),
        onTap: () => context.push('/dining'),
      ),
      _HomeShortcut(
        icon: Icons.explore_rounded,
        label: _textByLocale(context, '发现', 'Explore'),
        startColor: const Color(0xFF66BB6A),
        endColor: const Color(0xFF2E7D32),
        iconToneStart: const Color(0xFFE9FFE7),
        iconToneEnd: const Color(0xFF1B5E20),
        onTap: () => context.push('/travel'),
      ),
      _HomeShortcut(
        icon: Icons.settings_rounded,
        label: _textByLocale(context, '设置', 'Settings'),
        startColor: const Color(0xFFEF5350),
        endColor: const Color(0xFFC62828),
        iconToneStart: const Color(0xFFFFECE8),
        iconToneEnd: const Color(0xFFB71C1C),
        onTap: () => _showLanguageDialog(context),
      ),
    ];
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
                  color: Colors.white,
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 12),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(l10n.chinese, style: const TextStyle(color: Colors.white)),
                trailing: languageProvider.locale.languageCode == 'zh'
                    ? const Icon(CupertinoIcons.check_mark_circled_solid, color: Colors.white)
                    : const SizedBox.shrink(),
                onTap: () {
                  languageProvider.setChineseLanguage();
                  Navigator.pop(context);
                },
              ),
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(l10n.english, style: const TextStyle(color: Colors.white)),
                trailing: languageProvider.locale.languageCode == 'en'
                    ? const Icon(CupertinoIcons.check_mark_circled_solid, color: Colors.white)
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
                  color: Colors.white,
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
                      const Icon(CupertinoIcons.layers_alt, color: Colors.white70, size: 18),
                      Expanded(
                        child: Slider(
                          value: sliderValue,
                          min: 0.00,
                          max: 0.90,
                          divisions: 18,
                          activeColor: Colors.white,
                          inactiveColor: Colors.white38,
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
                        style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700),
                      ),
                    ],
                  );
                },
              ),
            ],
          ),
        );
      },
    );
  }
}

class _HomeShortcut {
  const _HomeShortcut({
    required this.icon,
    required this.label,
    required this.startColor,
    required this.endColor,
    required this.iconToneStart,
    required this.iconToneEnd,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final Color startColor;
  final Color endColor;
  final Color iconToneStart;
  final Color iconToneEnd;
  final VoidCallback onTap;
}
