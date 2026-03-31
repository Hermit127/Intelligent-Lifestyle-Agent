import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../l10n/app_localizations.dart';
import '../../providers/ui_settings_provider.dart';
import '../../services/api_service.dart';
import '../../widgets/liquid_glass.dart';

/// 餐厅推荐界面
class RestaurantScreen extends StatefulWidget {
  const RestaurantScreen({super.key});

  @override
  State<RestaurantScreen> createState() => _RestaurantScreenState();
}

class _RestaurantScreenState extends State<RestaurantScreen> {
  final _textController = TextEditingController();
  bool _isLoading = false;
  Map<String, dynamic>? _result;
  Position? _currentPosition;

  List<String> _getQuickTags(AppLocalizations l10n) => [
    '#${l10n.localSpecialty}',
    '#${l10n.quietEnvironment}',
    '#${l10n.suitableForDate}',
    '#${l10n.goodValue}',
  ];

  @override
  void initState() {
    super.initState();
    // 确保首次 build 完成后再触发定位，避免 ScaffoldMessenger 在 initState 阶段不可用
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _getCurrentLocation();
    });
  }

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _getCurrentLocation() async {
    try {
      final l10n = AppLocalizations.of(context)!;

      // Android 上通常存在“权限允许，但系统定位服务未开启”的情况
      final serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text('请先在系统中打开定位服务后重试'),
            action: SnackBarAction(
              label: '打开设置',
              onPressed: () => Geolocator.openLocationSettings(),
            ),
          ),
        );
        return;
      }

      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }

      if (permission == LocationPermission.whileInUse ||
          permission == LocationPermission.always) {
        final position = await Geolocator.getCurrentPosition(
          desiredAccuracy: LocationAccuracy.high,
          timeLimit: const Duration(seconds: 120),
        );
        if (!mounted) return;
        setState(() {
          _currentPosition = position;
        });
      } else if (permission == LocationPermission.deniedForever) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(l10n.cannotGetLocation),
            action: SnackBarAction(
              label: '打开设置',
              onPressed: () => Geolocator.openLocationSettings(),
            ),
          ),
        );
      }
    } catch (e) {
      debugPrint('获取位置失败: $e');
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('${AppLocalizations.of(context)!.cannotGetLocation}：$e'),
        ),
      );
    }
  }

  Future<void> _searchRestaurants() async {
    if (_textController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content:
                Text(AppLocalizations.of(context)!.enterDietaryNeeds)),
      );
      return;
    }

    if (_currentPosition == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content:
                Text(AppLocalizations.of(context)!.cannotGetLocation)),
      );
      return;
    }

    if (!mounted) return;
    setState(() {
      _isLoading = true;
    });

    try {
      final apiService = ApiService();
      final result = await apiService.recommendRestaurants(
        userInput: _textController.text.trim(),
        longitude: _currentPosition!.longitude,
        latitude: _currentPosition!.latitude,
      );

      if (result != null && result['success'] == true) {
        if (!mounted) return;
        setState(() {
          _result = result;
        });
      } else {
        throw Exception('Recommendation failed');
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text(AppLocalizations.of(context)!
                  .recommendFailed(e.toString()))),
        );
      }
    } finally {
      if (!mounted) return;
      setState(() {
        _isLoading = false;
      });
    }
  }

  Future<void> _openMapForRestaurant(Map<String, dynamic> restaurant) async {
    final l10n = AppLocalizations.of(context)!;
    final name = restaurant['name'] as String? ?? l10n.targetLocation;
    String? link = restaurant['amap_link'] as String?;

    final location = restaurant['location'];
    if ((link == null || link.isEmpty) && location is Map<String, dynamic>) {
      final lng = location['longitude'];
      final lat = location['latitude'];
      if (lng is num && lat is num) {
        link = 'https://uri.amap.com/marker?position=${lng.toDouble()},${lat.toDouble()}&name=$name&src=intelligent-lifestyle-agent';
      }
    }

    if (link == null || link.isEmpty) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.noLocationLink)),
      );
      return;
    }

    final uri = Uri.tryParse(link);
    if (uri == null) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.invalidLocationLink)),
      );
      return;
    }

    final ok = await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (!ok && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(l10n.cannotOpenMap(name))),
      );
    }
  }

  void _jumpToMenuRecognition(Map<String, dynamic> restaurant) {
    final l10n = AppLocalizations.of(context)!;
    final name = restaurant['name'] as String? ?? l10n.recommendedRestaurant;
    context.go('/dining', extra: {'restaurant_name': name});
  }

  // ────────── Neumorphic helpers ──────────

  List<BoxShadow> _neumorphicShadow({double intensity = 1.0}) => [
        BoxShadow(
          color: Colors.white.withValues(alpha: 0.8 * intensity),
          offset: const Offset(-4, -4),
          blurRadius: 10,
        ),
        BoxShadow(
          color: const Color(0xFFD1D9E6).withValues(alpha: 0.45 * intensity),
          offset: const Offset(4, 4),
          blurRadius: 10,
        ),
      ];

  Widget _buildSectionTitle(String title, Color barColor) {
    return Row(
      children: [
        Container(
          width: 4,
          height: 20,
          decoration: BoxDecoration(
            color: barColor,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 10),
        Text(
          title,
          style: const TextStyle(
            fontSize: 16,
            fontWeight: FontWeight.bold,
            color: Color(0xFF1A2B3C),
          ),
        ),
      ],
    );
  }

  // ────────── Build ──────────

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return Scaffold(
      backgroundColor: const Color(0xFFF0F4F8),
      floatingActionButton: _buildVoiceFab(),
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
            20, MediaQuery.of(context).padding.top + 12, 20, 100),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildTopNavBar(l10n),
            const SizedBox(height: 20),
            _buildHeroCard(l10n, cardOpacity),
            const SizedBox(height: 24),
            _buildLocationSection(l10n),
            const SizedBox(height: 24),
            _buildInputSection(l10n),
            const SizedBox(height: 20),
            _buildSearchButton(l10n),
            if (_result == null) ...[
              const SizedBox(height: 24),
              _buildExamplesCard(l10n),
            ],
            if (_result != null) ...[
              const SizedBox(height: 24),
              _buildResults(l10n),
            ],
          ],
        ),
      ),
    );
  }

  // ────────── Top nav ──────────

  Widget _buildTopNavBar(AppLocalizations l10n) {
    return Row(
      children: [
        GestureDetector(
          onTap: () => context.pop(),
          child: Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: const Color(0xFFEDF1F7),
              shape: BoxShape.circle,
              boxShadow: _neumorphicShadow(),
            ),
            child: const Icon(Icons.arrow_back_ios_new,
                size: 18, color: Color(0xFF3A4A5C)),
          ),
        ),
        Expanded(
          child: Center(
            child: Text(
              l10n.restaurantRecommendation,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: Color(0xFF1A2B3C),
              ),
            ),
          ),
        ),
        const SizedBox(width: 44),
      ],
    );
  }

  // ────────── Hero card ──────────

  Widget _buildHeroCard(AppLocalizations l10n, double cardOpacity) {
    return LiquidGlassCard(
      borderRadius: 28,
      fillOpacity: 0.78 * cardOpacity.clamp(0.8, 1.0),
      padding: const EdgeInsets.symmetric(vertical: 36, horizontal: 24),
      child: Column(
        children: [
          Container(
            width: 100,
            height: 100,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              gradient: const LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [Color(0xFFF2F5FA), Color(0xFFE4E9F2)],
              ),
              border:
                  Border.all(color: Colors.white.withValues(alpha: 0.6), width: 3),
              boxShadow: [
                BoxShadow(
                  color: Colors.white.withValues(alpha: 0.9),
                  offset: const Offset(-4, -4),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: const Color(0xFFCCD3DF).withValues(alpha: 0.55),
                  offset: const Offset(4, 4),
                  blurRadius: 10,
                ),
                BoxShadow(
                  color: const Color(0xFFD0D8E4).withValues(alpha: 0.3),
                  offset: const Offset(0, 2),
                  blurRadius: 4,
                  spreadRadius: 2,
                ),
              ],
            ),
            child: Center(
              child: Container(
                width: 60,
                height: 60,
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [Color(0xFF6B8AFF), Color(0xFF5B6FE6)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(18),
                  boxShadow: [
                    BoxShadow(
                      color: const Color(0xFF5B7FFF).withValues(alpha: 0.45),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                      spreadRadius: -2,
                    ),
                    BoxShadow(
                      color: const Color(0xFF5B7FFF).withValues(alpha: 0.2),
                      blurRadius: 6,
                      offset: const Offset(0, 2),
                    ),
                  ],
                ),
                child: const Icon(Icons.restaurant,
                    size: 30, color: Colors.white),
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            l10n.smartRestaurantRecommend,
            style: const TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
              color: Color(0xFF1A2B3C),
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 10),
          Text(
            l10n.restaurantRecommendDesc,
            style: const TextStyle(
              color: Color(0xFF8E9BB5),
              fontSize: 14,
              height: 1.5,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }

  // ────────── Location section ──────────

  Widget _buildLocationSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle(l10n.liveLocation, const Color(0xFF5B7FFF)),
        const SizedBox(height: 14),
        LiquidGlassCard(
          borderRadius: 22,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          child: Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: const Color(0xFFE8F0FE),
                  borderRadius: BorderRadius.circular(14),
                  boxShadow: _neumorphicShadow(intensity: 0.3),
                ),
                child: const Icon(Icons.location_on,
                    color: Color(0xFF5B7FFF), size: 24),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.currentCoordinates,
                      style: const TextStyle(
                        fontSize: 12,
                        color: Color(0xFF8E9BB5),
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      _currentPosition != null
                          ? '${_currentPosition!.latitude.toStringAsFixed(4)}, ${_currentPosition!.longitude.toStringAsFixed(4)}'
                          : l10n.locating,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: Color(0xFF1A2B3C),
                      ),
                    ),
                  ],
                ),
              ),
              GestureDetector(
                onTap: _getCurrentLocation,
                child: Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF5F8FF),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(
                      color: const Color(0xFF5B7FFF).withValues(alpha: 0.25),
                    ),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.navigation,
                          size: 16, color: Color(0xFF5B7FFF)),
                      const SizedBox(width: 4),
                      Text(
                        l10n.refreshLocation,
                        style: const TextStyle(
                          fontSize: 13,
                          color: Color(0xFF5B7FFF),
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ────────── Input section ──────────

  Widget _buildInputSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle(l10n.yourDietaryNeedsTitle, const Color(0xFFFFA726)),
        const SizedBox(height: 14),
        LiquidGlassCard(
          borderRadius: 22,
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              Container(
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [Color(0xFFF7F9FD), Color(0xFFF1F4FA)],
                  ),
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(
                      color: Colors.white.withValues(alpha: 0.6), width: 1),
                  boxShadow: [
                    const BoxShadow(
                      color: Color(0x18C5CFDC),
                      offset: Offset(3, 3),
                      blurRadius: 8,
                    ),
                    BoxShadow(
                      color: Colors.white.withValues(alpha: 0.75),
                      offset: const Offset(-3, -3),
                      blurRadius: 8,
                    ),
                  ],
                ),
                child: TextField(
                  controller: _textController,
                  maxLines: 3,
                  decoration: InputDecoration(
                    hintText: l10n.restaurantHint,
                    hintStyle: const TextStyle(
                        color: Color(0xFFABB8CC), fontSize: 14),
                    prefixIcon: const Padding(
                      padding:
                          EdgeInsets.only(left: 14, right: 8, bottom: 40),
                      child: Icon(Icons.auto_awesome,
                          color: Color(0xFFFFA726), size: 22),
                    ),
                    prefixIconConstraints:
                        const BoxConstraints(minWidth: 44),
                    border: InputBorder.none,
                    contentPadding: const EdgeInsets.symmetric(
                        horizontal: 16, vertical: 16),
                  ),
                ),
              ),
              const SizedBox(height: 14),
              SizedBox(
                width: double.infinity,
                child: Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _getQuickTags(l10n).map((tag) {
                    final isActive = _textController.text.contains(tag);
                    return GestureDetector(
                      onTap: () {
                        final current = _textController.text.trim();
                        if (current.contains(tag)) {
                          _textController.text =
                              current.replaceAll(tag, '').trim();
                        } else {
                          _textController.text =
                              current.isEmpty ? tag : '$current $tag';
                        }
                        setState(() {});
                      },
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 14, vertical: 8),
                        decoration: BoxDecoration(
                          color: isActive
                              ? const Color(0xFFFFF3E0)
                              : const Color(0xFFF3F6FB),
                          borderRadius: BorderRadius.circular(20),
                          border: Border.all(
                            color: isActive
                                ? const Color(0xFFFFA726).withValues(alpha: 0.4)
                                : const Color(0xFFE0E5EE),
                          ),
                        ),
                        child: Text(
                          tag,
                          style: TextStyle(
                            fontSize: 13,
                            color: isActive
                                ? const Color(0xFFE68A00)
                                : const Color(0xFF6B7A8D),
                            fontWeight: isActive
                                ? FontWeight.w600
                                : FontWeight.normal,
                          ),
                        ),
                      ),
                    );
                  }).toList(),
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }

  // ────────── CTA button ──────────

  Widget _buildSearchButton(AppLocalizations l10n) {
    return GestureDetector(
      onTap: _isLoading ? null : _searchRestaurants,
      child: Container(
        height: 56,
        decoration: BoxDecoration(
          gradient: _isLoading
              ? LinearGradient(
                  colors: [Colors.grey.shade400, Colors.grey.shade500],
                )
              : const LinearGradient(
                  colors: [Color(0xFF5B8EFF), Color(0xFF7C5BFF)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
          borderRadius: BorderRadius.circular(28),
          boxShadow: _isLoading
              ? []
              : [
                  BoxShadow(
                    color: const Color(0xFF5B7FFF).withValues(alpha: 0.4),
                    blurRadius: 16,
                    offset: const Offset(0, 6),
                  ),
                ],
        ),
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            if (_isLoading)
              const SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(
                  strokeWidth: 2.5,
                  valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                ),
              )
            else
              const Icon(Icons.search, color: Colors.white, size: 22),
            const SizedBox(width: 10),
            Text(
              _isLoading ? l10n.recommending : l10n.findRestaurants,
              style: const TextStyle(
                color: Colors.white,
                fontSize: 17,
                fontWeight: FontWeight.bold,
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ────────── Examples card ──────────

  Widget _buildExamplesCard(AppLocalizations l10n) {
    final examples = [
      l10n.searchExample1,
      l10n.searchExample2,
      l10n.searchExample3,
    ];
    return LiquidGlassCard(
      borderRadius: 20,
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Text('💡', style: TextStyle(fontSize: 20)),
              const SizedBox(width: 8),
              Text(
                l10n.trySearching,
                style: const TextStyle(
                  fontWeight: FontWeight.bold,
                  fontSize: 15,
                  color: Color(0xFF1A2B3C),
                ),
              ),
            ],
          ),
          const SizedBox(height: 14),
          ...examples.asMap().entries.map((entry) {
            final icons = [
              Icons.auto_awesome,
              Icons.access_time,
              Icons.auto_awesome,
            ];
            return Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: GestureDetector(
                onTap: () {
                  _textController.text = entry.value;
                  setState(() {});
                },
                child: Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(
                      horizontal: 16, vertical: 14),
                  decoration: BoxDecoration(
                    color: const Color(0xFFF5F8FC),
                    borderRadius: BorderRadius.circular(14),
                    boxShadow: [
                      BoxShadow(
                        color: const Color(0xFFD1D9E6).withValues(alpha: 0.2),
                        offset: const Offset(2, 2),
                        blurRadius: 4,
                      ),
                    ],
                  ),
                  child: Row(
                    children: [
                      Icon(icons[entry.key],
                          size: 18, color: const Color(0xFF8E9BB5)),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(
                          entry.value,
                          style: const TextStyle(
                            color: Color(0xFF3A4A5C),
                            fontSize: 14,
                            height: 1.4,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            );
          }),
        ],
      ),
    );
  }

  // ────────── Voice FAB ──────────

  Widget _buildVoiceFab() {
    return Container(
      width: 56,
      height: 56,
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [Color(0xFF5B8EFF), Color(0xFF5B7FFF)],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(18),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFF5B7FFF).withValues(alpha: 0.4),
            blurRadius: 14,
            offset: const Offset(0, 5),
          ),
        ],
      ),
      child: const Icon(Icons.mic, color: Colors.white, size: 26),
    );
  }

  // ────────── Results ──────────

  Widget _buildResults(AppLocalizations l10n) {
    final restaurants = _result!['restaurants'] as List? ?? [];
    final summary = _result!['recommendation_summary'] as String?;
    final intent = _result!['intent'] as Map<String, dynamic>?;
    final comparisonTable = _result!['comparison_table'] as List? ?? [];
    final attractions = _result!['attractions'] as List? ?? [];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (summary != null) ...[
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFFFFF8EE), Color(0xFFFFF3E0)],
              ),
              borderRadius: BorderRadius.circular(18),
              border: Border.all(
                color: const Color(0xFFFFA726).withValues(alpha: 0.2),
              ),
              boxShadow: _neumorphicShadow(intensity: 0.4),
            ),
            child: Row(
              children: [
                const Icon(Icons.lightbulb,
                    color: Color(0xFFFFA726), size: 22),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    summary,
                    style: const TextStyle(
                      fontSize: 14,
                      color: Color(0xFF5A4A2A),
                      height: 1.5,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
        ],

        if (intent != null) ...[
          _buildIntentCard(intent, l10n),
          const SizedBox(height: 16),
        ],

        if (comparisonTable.isNotEmpty) ...[
          _buildComparisonSection(comparisonTable, l10n),
          const SizedBox(height: 16),
        ],

        if (attractions.isNotEmpty) ...[
          _buildAttractionsSection(attractions, l10n),
          const SizedBox(height: 16),
        ],

        _buildSectionTitle(
            l10n.foundNRestaurants(restaurants.length), const Color(0xFF5B7FFF)),
        const SizedBox(height: 12),
        ...restaurants
            .map((r) => _buildRestaurantCard(r as Map<String, dynamic>, l10n)),
      ],
    );
  }

  Widget _buildIntentCard(Map<String, dynamic> intent, AppLocalizations l10n) {
    return LiquidGlassCard(
      borderRadius: 18,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(Icons.psychology, size: 20, color: Color(0xFF5B7FFF)),
              const SizedBox(width: 8),
              Text(l10n.understandNeeds,
                  style: const TextStyle(
                    fontWeight: FontWeight.bold,
                    color: Color(0xFF1A2B3C),
                  )),
            ],
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              if (intent['cuisine_type'] != null)
                _intentChip(
                    l10n.cuisineType(intent['cuisine_type']!), Icons.restaurant_menu),
              if (intent['taste_preference'] != null)
                _intentChip(
                    l10n.tastePreference(_getTasteText(intent['taste_preference'], l10n)),
                    Icons.local_dining),
              if (intent['budget_range'] != null)
                _intentChip(
                    l10n.budgetRange(_getBudgetText(intent['budget_range'], l10n)),
                    Icons.attach_money),
            ],
          ),
        ],
      ),
    );
  }

  Widget _intentChip(String text, IconData icon) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: const Color(0xFFF5F8FC),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: const Color(0xFFE0E5EE)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 16, color: const Color(0xFF5B7FFF)),
          const SizedBox(width: 6),
          Text(text,
              style:
                  const TextStyle(fontSize: 13, color: Color(0xFF3A4A5C))),
        ],
      ),
    );
  }

  String _getTasteText(String taste, AppLocalizations l10n) {
    switch (taste) {
      case 'light':
        return l10n.tasteLight;
      case 'heavy':
        return l10n.tasteHeavy;
      default:
        return l10n.tasteNormal;
    }
  }

  String _getBudgetText(String budget, AppLocalizations l10n) {
    switch (budget) {
      case 'low':
        return l10n.budgetLow;
      case 'medium':
        return l10n.budgetMedium;
      case 'high':
        return l10n.budgetHigh;
      default:
        return budget;
    }
  }

  Widget _buildRestaurantCard(Map<String, dynamic> restaurant, AppLocalizations l10n) {
    final name = restaurant['name'] as String;
    final address = restaurant['address'] as String?;
    final distance = restaurant['distance'] as int;
    final rating = restaurant['rating'] as String?;
    final cost = restaurant['cost'] as String?;
    final tel = restaurant['tel'] as String?;
    final reason = restaurant['recommendation_reason'] as String?;
    final imageUrl = restaurant['image_url'] as String?;

    return LiquidGlassCard(
      margin: const EdgeInsets.only(bottom: 14),
      borderRadius: 20,
      padding: const EdgeInsets.all(18),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (imageUrl != null && imageUrl.isNotEmpty) ...[
            ClipRRect(
              borderRadius: BorderRadius.circular(14),
              child: Image.network(
                imageUrl,
                width: double.infinity,
                height: 140,
                fit: BoxFit.cover,
                errorBuilder: (context, error, stackTrace) {
                  return const SizedBox.shrink();
                },
              ),
            ),
            const SizedBox(height: 12),
          ],
          Row(
            children: [
              Expanded(
                child: Text(
                  name,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: Color(0xFF1A2B3C),
                  ),
                ),
              ),
              if (rating != null)
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(
                      colors: [Color(0xFFFFA726), Color(0xFFFF9100)],
                    ),
                    borderRadius: BorderRadius.circular(14),
                  ),
                  child: Row(
                    children: [
                      const Icon(Icons.star, size: 14, color: Colors.white),
                      const SizedBox(width: 4),
                      Text(rating,
                          style: const TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.bold,
                            fontSize: 13,
                          )),
                    ],
                  ),
                ),
            ],
          ),
          const SizedBox(height: 10),
          if (address != null) ...[
            Row(
              children: [
                const Icon(Icons.location_on,
                    size: 16, color: Color(0xFF8E9BB5)),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(address,
                      style: const TextStyle(
                          fontSize: 13, color: Color(0xFF6B7A8D))),
                ),
              ],
            ),
            const SizedBox(height: 6),
          ],
          Row(
            children: [
              const Icon(Icons.directions_walk,
                  size: 16, color: Color(0xFF8E9BB5)),
              const SizedBox(width: 6),
              Text(l10n.distanceMeterLabel(distance),
                  style: const TextStyle(
                      fontSize: 13, color: Color(0xFF6B7A8D))),
              if (cost != null) ...[
                const SizedBox(width: 16),
                const Icon(Icons.attach_money,
                    size: 16, color: Color(0xFF8E9BB5)),
                Text(l10n.perPersonCost(cost!),
                    style: const TextStyle(
                        fontSize: 13, color: Color(0xFF6B7A8D))),
              ],
            ],
          ),
          if (reason != null) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: const Color(0xFFF8F5FF),
                borderRadius: BorderRadius.circular(14),
                border: Border.all(
                  color: const Color(0xFF9B6FFF).withValues(alpha: 0.15),
                ),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Icon(Icons.auto_awesome,
                      size: 16, color: Color(0xFF9B6FFF)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(reason,
                        style: const TextStyle(
                          fontSize: 13,
                          color: Color(0xFF5A4A6A),
                          height: 1.4,
                        )),
                  ),
                ],
              ),
            ),
          ],
          if (tel != null) ...[
            const SizedBox(height: 10),
            Row(
              children: [
                const Icon(Icons.phone, size: 16, color: Color(0xFF8E9BB5)),
                const SizedBox(width: 6),
                Text(tel,
                    style: const TextStyle(
                        fontSize: 13, color: Color(0xFF6B7A8D))),
              ],
            ),
          ],
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: OutlinedButton.icon(
                  onPressed: () => _openMapForRestaurant(restaurant),
                  icon: const Icon(Icons.near_me_rounded, size: 16),
                  label: Text(l10n.mapLocation),
                ),
              ),
              const SizedBox(width: 10),
              Expanded(
                child: ElevatedButton.icon(
                  onPressed: () => _jumpToMenuRecognition(restaurant),
                  icon: const Icon(Icons.camera_alt_rounded, size: 16),
                  label: Text(l10n.goScanMenu),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildComparisonSection(List comparisonTable, AppLocalizations l10n) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFFEEF6FF),
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l10n.compareRestaurants,
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.bold,
              color: Color(0xFF1A2B3C),
            ),
          ),
          const SizedBox(height: 10),
          ...comparisonTable.map((item) {
            final row = item as Map<String, dynamic>;
            final rank = row['rank']?.toString() ?? '-';
            final name = row['name']?.toString() ?? l10n.unknownRestaurant;
            final rating = row['rating']?.toString() ?? '-';
            final cost = row['cost']?.toString() ?? '-';
            final distance = row['distance'];
            return Container(
              margin: const EdgeInsets.only(bottom: 8),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Row(
                children: [
                  CircleAvatar(
                    radius: 12,
                    backgroundColor: const Color(0xFF5B7FFF),
                    child: Text(
                      rank,
                      style: const TextStyle(color: Colors.white, fontSize: 12),
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      name,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                  ),
                  Text('⭐$rating  ¥$cost  ${distance ?? '-'}m'),
                ],
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildAttractionsSection(List attractions, AppLocalizations l10n) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFFFFF7EC),
        borderRadius: BorderRadius.circular(18),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l10n.nearbyAttractionRating,
            style: const TextStyle(
              fontSize: 16,
              fontWeight: FontWeight.bold,
              color: Color(0xFF1A2B3C),
            ),
          ),
          const SizedBox(height: 10),
          ...attractions.take(3).map((item) {
            final row = item as Map<String, dynamic>;
            final name = row['name']?.toString() ?? l10n.attractionLabel;
            final rating = row['rating']?.toString() ?? '-';
            final imageUrl = row['image_url'] as String?;
            return Container(
              margin: const EdgeInsets.only(bottom: 10),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Row(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(8),
                    child: (imageUrl != null && imageUrl.isNotEmpty)
                        ? Image.network(
                            imageUrl,
                            width: 56,
                            height: 56,
                            fit: BoxFit.cover,
                            errorBuilder: (context, error, stackTrace) =>
                                Container(
                              width: 56,
                              height: 56,
                              color: const Color(0xFFF2F2F2),
                              child: const Icon(Icons.landscape),
                            ),
                          )
                        : Container(
                            width: 56,
                            height: 56,
                            color: const Color(0xFFF2F2F2),
                            child: const Icon(Icons.landscape),
                          ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      name,
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                  ),
                  Text('⭐$rating'),
                ],
              ),
            );
          }),
        ],
      ),
    );
  }
}
