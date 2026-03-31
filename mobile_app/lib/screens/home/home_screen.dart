import 'package:image_picker/image_picker.dart';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/cupertino.dart';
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
  int _todayCalories = 0;
  int _calorieGoal = 2000;

  static const _darkText = Color(0xFF1A2B3C);
  static const _labelText = Color(0xFF8E9BB5);

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      _loadData();
      _loadWeather();
    });
  }

  @override
  void dispose() {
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
          _todayCalories = (result['consumed_calories'] as num?)?.toInt() ?? 0;
          _calorieGoal = (result['target_calories'] as num?)?.toInt() ?? 2000;
        });
      }
    } catch (_) {}
  }

  Future<void> _handleRefresh() async {
    await Future.wait([_loadData(), _loadWeather()]);
  }

  Future<void> _loadWeather() async {
    if (!mounted) return;
    setState(() => _isLoadingWeather = true);
    try {
      final weather = await _weatherService
          .getCurrentWeather()
          .timeout(
            const Duration(seconds: 20),
            onTimeout: () => _weatherService.getMockWeatherForUi(),
          );
      if (!mounted) return;
      setState(() {
        _weatherData = weather;
        _isLoadingWeather = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() => _isLoadingWeather = false);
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

  bool _isZh(BuildContext context) =>
      Localizations.localeOf(context).languageCode == 'zh';

  String _formatDateText(BuildContext context) {
    final now = DateTime.now();
    final mm = now.month.toString().padLeft(2, '0');
    final dd = now.day.toString().padLeft(2, '0');
    if (_isZh(context)) return '${now.year}年$mm月$dd日';
    return '${now.year}-$mm-$dd';
  }

  // ─── build ───

  @override
  Widget build(BuildContext context) {
    final userProvider = context.watch<UserProvider>();
    final tokenProvider = context.watch<TokenProvider>();
    final languageProvider = context.watch<LanguageProvider>();
    final uiSettings = context.watch<UiSettingsProvider>();
    final profile = userProvider.profile;

    return Scaffold(
      backgroundColor: uiSettings.hasCustomBackground
          ? Colors.transparent
          : const Color(0xFFF0F4F8),
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: _handleRefresh,
          child: CustomScrollView(
            controller: _scrollController,
            physics: const AlwaysScrollableScrollPhysics(),
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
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
                      _buildHeroCard(context),
                      const SizedBox(height: 16),
                      _buildServiceCards(context),
                    ],
                  ),
                ),
              ),
              SliverFillRemaining(
                hasScrollBody: false,
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(16, 18, 16, 16),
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
    );
  }

  // ─── Status Strip ───

  Widget _buildStatusStrip(
    BuildContext context, {
    required dynamic profile,
    required int tokenBalance,
    required LanguageProvider languageProvider,
  }) {
    final l10n = AppLocalizations.of(context)!;
    final displayName =
        profile?.nickname ?? profile?.username ?? l10n.user;
    final weather = _weatherData?['weather'] ??
        l10n.weatherLabel;
    final temperature =
        _weatherData?['temperature']?.toString() ?? '--';

    return LiquidGlassCard(
      borderRadius: 24,
      padding: const EdgeInsets.fromLTRB(14, 10, 10, 10),
      child: Row(
        children: [
          _buildAvatar(profile, displayName),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _formatDateText(context),
                  style: const TextStyle(
                    color: _labelText,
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
                    color: _darkText,
                    fontSize: 17,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
          _neumorphicPill(
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (_isLoadingWeather)
                  const SizedBox(
                    width: 12,
                    height: 12,
                    child: CircularProgressIndicator(
                        strokeWidth: 1.8, color: Color(0xFF5B7FFF)),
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
                    color: _darkText,
                    fontSize: 13,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 6),
          _buildTokenPill(tokenBalance),
          const SizedBox(width: 4),
          _buildCircleButton(
            icon: languageProvider.isChineseLanguage
                ? CupertinoIcons.globe
                : CupertinoIcons.textformat,
            onTap: () => _showLanguageDialog(context),
          ),
        ],
      ),
    );
  }

  Widget _buildAvatar(dynamic profile, String displayName) {
    return GestureDetector(
      onTap: () => context.push('/user'),
      child: Container(
        width: 44,
        height: 44,
        decoration: BoxDecoration(
          color: const Color(0xFFF0F3F8),
          shape: BoxShape.circle,
          border: Border.all(
              color: Colors.white.withValues(alpha: 0.6), width: 1.5),
          boxShadow: [
            BoxShadow(
              color: Colors.white.withValues(alpha: 0.7),
              offset: const Offset(-2, -2),
              blurRadius: 4,
            ),
            BoxShadow(
              color: const Color(0xFFD1D9E6).withValues(alpha: 0.3),
              offset: const Offset(2, 2),
              blurRadius: 4,
            ),
          ],
        ),
        child: ClipOval(
          child:
              profile?.avatarUrl != null && profile!.avatarUrl!.isNotEmpty
                  ? CachedNetworkImage(
                      imageUrl:
                          ApiConstants.staticBaseUrl + profile.avatarUrl!,
                      fit: BoxFit.cover,
                      width: 44,
                      height: 44,
                    )
                  : Center(
                      child: Text(
                        displayName
                            .toString()
                            .substring(0, 1)
                            .toUpperCase(),
                        style: const TextStyle(
                          color: _darkText,
                          fontWeight: FontWeight.w700,
                          fontSize: 16,
                        ),
                      ),
                    ),
        ),
      ),
    );
  }

  Widget _buildTokenPill(int balance) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFFFFB800), Color(0xFFF09819)],
        ),
        borderRadius: BorderRadius.circular(20),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFFFFB800).withValues(alpha: 0.3),
            blurRadius: 6,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(CupertinoIcons.bolt_fill,
              color: Colors.white, size: 14),
          const SizedBox(width: 4),
          Text(
            '$balance',
            style: const TextStyle(
              color: Colors.white,
              fontSize: 13,
              fontWeight: FontWeight.w700,
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildCircleButton({
    required IconData icon,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 36,
        height: 36,
        decoration: BoxDecoration(
          color: const Color(0xFFF0F3F8),
          shape: BoxShape.circle,
          boxShadow: [
            BoxShadow(
              color: Colors.white.withValues(alpha: 0.7),
              offset: const Offset(-2, -2),
              blurRadius: 4,
            ),
            BoxShadow(
              color: const Color(0xFFD1D9E6).withValues(alpha: 0.3),
              offset: const Offset(2, 2),
              blurRadius: 4,
            ),
          ],
        ),
        child: Icon(icon, color: _labelText, size: 18),
      ),
    );
  }

  Widget _neumorphicPill({required Widget child}) {
    return LiquidGlassCard(
      borderRadius: 20,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      enableShadow: false,
      child: child,
    );
  }

  // ─── Hero Card ───

  Widget _buildHeroCard(BuildContext context) {
    return LiquidGlassCard(
      borderRadius: 24,
      padding: const EdgeInsets.all(18),
      child: Column(
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  AppLocalizations.of(context)!.smartHome,
                  style: const TextStyle(
                    color: _darkText,
                    fontSize: 22,
                    fontWeight: FontWeight.w800,
                  ),
                ),
              ),
              _neumorphicPill(
                child: Text(
                  _getGreeting(context),
                  style: const TextStyle(color: _labelText, fontSize: 12),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ─── Service Cards ───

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
        SizedBox(height: 160, child: _buildTravelCard(context)),
        const SizedBox(height: 10),
        _buildMoreServicesCard(context),
      ],
    );
  }

  Widget _buildDiningCard(BuildContext context) {
    final hour = DateTime.now().hour;
    late String message;
    late String emoji;
    final l10n = AppLocalizations.of(context)!;
    if (hour >= 21 || hour < 6) {
      message = l10n.lateNightSnack;
      emoji = '🍔';
    } else if (hour < 10) {
      message = l10n.morningBreakfast;
      emoji = '🥐';
    } else if (hour < 14) {
      message = l10n.lunchTime;
      emoji = '🍜';
    } else if (hour < 17) {
      message = l10n.teaTime;
      emoji = '☕';
    } else {
      message = l10n.dinnerTime;
      emoji = '🍲';
    }

    return GestureDetector(
      onTap: () async {
        await context.push('/dining');
        if (mounted) _loadCalories();
      },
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
                    Row(
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          decoration: BoxDecoration(
                            color: Colors.white.withValues(alpha: 0.85),
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          l10n.diningAssistant,
                          style: TextStyle(
                            color: Colors.white.withValues(alpha: 0.85),
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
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
                        border: Border.all(
                            color: Colors.white.withValues(alpha: 0.3)),
                      ),
                      child: Text(
                        l10n.viewRecommend,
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
                  child:
                      Text(emoji, style: const TextStyle(fontSize: 52)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildCalorieCard(BuildContext context) {
    final progress =
        _calorieGoal > 0 ? (_todayCalories / _calorieGoal).clamp(0.0, 1.0) : 0.0;
    final percentage = (progress * 100).toInt();
    final ringColor = progress >= 1.0
        ? const Color(0xFF4CD964)
        : progress >= 0.5
            ? const Color(0xFFF0724B)
            : const Color(0xFFF0724B);

    return GestureDetector(
      onTap: () async {
        await context.push('/dining/calculator');
        if (mounted) _loadCalories();
      },
      child: LiquidGlassCard(
        borderRadius: 22,
        padding: const EdgeInsets.all(14),
        child: Column(
          children: [
            Row(
              children: [
                const Text('🔥', style: TextStyle(fontSize: 16)),
                const SizedBox(width: 4),
                Expanded(
                  child: Text(
                    AppLocalizations.of(context)!.caloriesLabel,
                    style: const TextStyle(
                      color: Color(0xFFF0724B),
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
            const Spacer(),
            SizedBox(
              width: 80,
              height: 80,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  SizedBox.expand(
                    child: CircularProgressIndicator(
                      value: progress,
                      strokeWidth: 6,
                      strokeCap: StrokeCap.round,
                      backgroundColor:
                          const Color(0xFFD8DFE9).withValues(alpha: 0.4),
                      valueColor:
                          AlwaysStoppedAnimation<Color>(ringColor),
                    ),
                  ),
                  Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(
                        '$_todayCalories',
                        style: const TextStyle(
                          color: _darkText,
                          fontSize: 22,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      Text(
                        '$percentage%',
                        style: TextStyle(
                          color: ringColor,
                          fontSize: 11,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ),
            const Spacer(),
            Text(
              AppLocalizations.of(context)!.caloriesDisplay(
                  '$_todayCalories', '$_calorieGoal'),
              style: const TextStyle(color: _labelText, fontSize: 10),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildTravelCard(BuildContext context) {
    final hour = DateTime.now().hour;
    late String title;
    late String subtitle;
    final l10n = AppLocalizations.of(context)!;
    if (hour >= 6 && hour < 12) {
      title = l10n.startYourTrip;
      subtitle = l10n.aiPlansJourney;
    } else if (hour >= 12 && hour < 18) {
      title = l10n.exploreNewPlaces;
      subtitle = l10n.discoverSpots;
    } else {
      title = l10n.planTomorrow;
      subtitle = l10n.planAheadEasy;
    }

    return GestureDetector(
      onTap: () => context.push('/travel'),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(22),
        child: Container(
          padding: const EdgeInsets.fromLTRB(18, 16, 12, 16),
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF5B8EFF), Color(0xFF7C6BFF)],
            ),
            borderRadius: BorderRadius.circular(22),
          ),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Row(
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          decoration: const BoxDecoration(
                            color: Color(0xFF4CD964),
                            shape: BoxShape.circle,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          l10n.travelAssistant,
                          style: TextStyle(
                            color: Colors.white.withValues(alpha: 0.85),
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      title,
                      style: const TextStyle(
                        color: Colors.white,
                        fontSize: 21,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      subtitle,
                      style: TextStyle(
                        color: Colors.white.withValues(alpha: 0.80),
                        fontSize: 13,
                      ),
                    ),
                    const SizedBox(height: 10),
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 14, vertical: 7),
                      decoration: BoxDecoration(
                        color: Colors.white.withValues(alpha: 0.22),
                        borderRadius: BorderRadius.circular(20),
                        border: Border.all(
                            color: Colors.white.withValues(alpha: 0.3)),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          const Icon(Icons.explore,
                              color: Colors.white, size: 14),
                          const SizedBox(width: 6),
                          Text(
                            l10n.planNow,
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const Text('🗺️', style: TextStyle(fontSize: 52)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMoreServicesCard(BuildContext context) {
    return LiquidGlassCard(
      borderRadius: 22,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            AppLocalizations.of(context)!.moreServices,
            style: const TextStyle(
              color: _darkText,
              fontSize: 15,
              fontWeight: FontWeight.w600,
            ),
          ),
          const SizedBox(height: 14),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              _miniServiceIcon(
                icon: Icons.location_on_rounded,
                label: AppLocalizations.of(context)!.nearbyLabel,
                color: const Color(0xFF007AFF),
                onTap: () => context.push('/restaurant'),
              ),
              _miniServiceIcon(
                icon: Icons.monitor_heart_rounded,
                label: AppLocalizations.of(context)!.healthProfile,
                color: const Color(0xFFFF3B30),
                onTap: () => context.push('/user/health'),
              ),
              _miniServiceIcon(
                icon: Icons.emergency_rounded,
                label: AppLocalizations.of(context)!.sosLabel,
                color: const Color(0xFFFF9500),
                onTap: () => context.push('/emergency'),
              ),
              _miniServiceIcon(
                icon: Icons.alt_route_rounded,
                label: AppLocalizations.of(context)!.routeLabel,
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
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  color.withValues(alpha: 0.15),
                  color.withValues(alpha: 0.08),
                ],
              ),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(
                  color: Colors.white.withValues(alpha: 0.5), width: 1),
              boxShadow: [
                BoxShadow(
                  color: Colors.white.withValues(alpha: 0.7),
                  offset: const Offset(-2, -2),
                  blurRadius: 4,
                ),
                BoxShadow(
                  color: const Color(0xFFD1D9E6).withValues(alpha: 0.3),
                  offset: const Offset(2, 2),
                  blurRadius: 4,
                ),
              ],
            ),
            child: Icon(icon, color: color, size: 22),
          ),
          const SizedBox(height: 6),
          Text(
            label,
            style: const TextStyle(
              color: _labelText,
              fontSize: 11,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ),
    );
  }

  // ─── Bottom Dock ───

  Widget _buildDock(BuildContext context) {
    const accentColor = Color(0xFF5B7FFF);
    const selectedIdx = 0;

    final l10n = AppLocalizations.of(context)!;
    final labels = [
      l10n.homeTab,
      l10n.profileTab,
      l10n.settingsTab,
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
      borderRadius: 28,
      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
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
                padding: const EdgeInsets.symmetric(vertical: 10),
                decoration: BoxDecoration(
                  color: isSelected
                      ? Colors.white.withValues(alpha: 0.7)
                      : Colors.transparent,
                  borderRadius: BorderRadius.circular(22),
                  boxShadow: isSelected
                      ? [
                          BoxShadow(
                            color: Colors.white.withValues(alpha: 0.6),
                            offset: const Offset(-2, -2),
                            blurRadius: 4,
                          ),
                          BoxShadow(
                            color: const Color(0xFFD1D9E6)
                                .withValues(alpha: 0.2),
                            offset: const Offset(2, 2),
                            blurRadius: 4,
                          ),
                        ]
                      : [],
                ),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      icons[i],
                      size: 22,
                      color: isSelected ? accentColor : _labelText,
                    ),
                    const SizedBox(height: 3),
                    Text(
                      labels[i],
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 10,
                        fontWeight: isSelected
                            ? FontWeight.w600
                            : FontWeight.w500,
                        color: isSelected ? accentColor : _labelText,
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

  // ─── Language Dialog ───

  void _showLanguageDialog(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final languageProvider = context.read<LanguageProvider>();
    final uiSettingsProvider = context.read<UiSettingsProvider>();

    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (BuildContext ctx) {
        return LiquidGlassCard(
          borderRadius: 24,
          margin: const EdgeInsets.all(12),
          padding: const EdgeInsets.fromLTRB(16, 14, 16, 24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                l10n.languageSettings,
                style: const TextStyle(
                  color: _darkText,
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const SizedBox(height: 12),
              _buildDialogOption(
                label: l10n.chinese,
                selected: languageProvider.locale.languageCode == 'zh',
                onTap: () {
                  languageProvider.setChineseLanguage();
                  Navigator.pop(ctx);
                },
              ),
              _buildDialogOption(
                label: l10n.english,
                selected: languageProvider.locale.languageCode == 'en',
                onTap: () {
                  languageProvider.setEnglishLanguage();
                  Navigator.pop(ctx);
                },
              ),
              const SizedBox(height: 14),
              Text(
                AppLocalizations.of(context)!.backgroundSettings,
                style: const TextStyle(
                  color: _labelText,
                  fontSize: 14,
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: _buildDialogButton(
                      icon: CupertinoIcons.photo,
                      label: AppLocalizations.of(context)!.pickPhoto,
                      color: const Color(0xFF5B7FFF),
                      onTap: () async {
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
                          if (ctx.mounted) Navigator.pop(ctx);
                        }
                      },
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: _buildDialogButton(
                      icon: CupertinoIcons.arrow_counterclockwise,
                      label: AppLocalizations.of(context)!.resetDefault,
                      color: uiSettingsProvider.hasCustomBackground
                          ? _labelText
                          : const Color(0xFFC6C6C8),
                      onTap: uiSettingsProvider.hasCustomBackground
                          ? () async {
                              await uiSettingsProvider.resetBackground();
                              if (ctx.mounted) Navigator.pop(ctx);
                            }
                          : null,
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

  Widget _buildDialogOption({
    required String label,
    required bool selected,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      behavior: HitTestBehavior.opaque,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 12),
        child: Row(
          children: [
            Text(label,
                style: const TextStyle(color: _darkText, fontSize: 16)),
            const Spacer(),
            if (selected)
              const Icon(CupertinoIcons.check_mark_circled_solid,
                  color: Color(0xFF5B7FFF), size: 22),
          ],
        ),
      ),
    );
  }

  Widget _buildDialogButton({
    required IconData icon,
    required String label,
    required Color color,
    VoidCallback? onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10),
        decoration: BoxDecoration(
          color: const Color(0xFFF0F3F8),
          borderRadius: BorderRadius.circular(12),
          border:
              Border.all(color: Colors.white.withValues(alpha: 0.5)),
          boxShadow: [
            BoxShadow(
              color: Colors.white.withValues(alpha: 0.7),
              offset: const Offset(-2, -2),
              blurRadius: 4,
            ),
            BoxShadow(
              color: const Color(0xFFD1D9E6).withValues(alpha: 0.3),
              offset: const Offset(2, 2),
              blurRadius: 4,
            ),
          ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 16, color: color),
            const SizedBox(width: 6),
            Text(
              label,
              style: TextStyle(
                color: color,
                fontSize: 14,
                fontWeight: FontWeight.w500,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
