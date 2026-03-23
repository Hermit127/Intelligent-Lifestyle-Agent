import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../l10n/app_localizations.dart';
import '../../providers/ui_settings_provider.dart';
import '../../services/api_service.dart';

/// 紧急服务推荐界面
class EmergencyScreen extends StatefulWidget {
  const EmergencyScreen({super.key});

  @override
  State<EmergencyScreen> createState() => _EmergencyScreenState();
}

class _EmergencyScreenState extends State<EmergencyScreen> {
  final _textController = TextEditingController();
  bool _isLoading = false;
  Map<String, dynamic>? _result;
  Position? _currentPosition;

  @override
  void initState() {
    super.initState();
    _getCurrentLocation();
  }

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _getCurrentLocation() async {
    try {
      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }

      if (permission == LocationPermission.whileInUse ||
          permission == LocationPermission.always) {
        final position = await Geolocator.getCurrentPosition();
        if (!mounted) return;
        setState(() {
          _currentPosition = position;
        });
      }
    } catch (e) {
      debugPrint('获取位置失败: $e');
    }
  }

  Future<void> _searchEmergencyServices() async {
    if (_textController.text.trim().isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content: Text(
                AppLocalizations.of(context)!.describeEmergencySituation)),
      );
      return;
    }

    if (_currentPosition == null) {
      await _getCurrentLocation();
      if (_currentPosition == null) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content:
                  Text(AppLocalizations.of(context)!.cannotGetLocation)),
        );
        return;
      }
    }

    if (!mounted) return;
    setState(() => _isLoading = true);

    try {
      final apiService = ApiService();
      final now = DateTime.now();
      final currentTime =
          '${now.hour.toString().padLeft(2, '0')}:${now.minute.toString().padLeft(2, '0')}';

      final result = await apiService.recommendEmergencyServices(
        userInput: _textController.text.trim(),
        longitude: _currentPosition!.longitude,
        latitude: _currentPosition!.latitude,
        currentTime: currentTime,
      );

      if (result != null && result['success'] == true) {
        if (!mounted) return;
        setState(() => _result = result);
      } else {
        throw Exception('推荐失败');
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
      setState(() => _isLoading = false);
    }
  }

  // ────────── Style helpers ──────────

  static const _pageBg = Color(0xFFF0F4F8);
  static const _darkText = Color(0xFF1A2B3C);
  static const _labelText = Color(0xFF8E9BB5);
  static const _emergencyRed = Color(0xFFE74C5A);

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
            color: _darkText,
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
      backgroundColor: _pageBg,
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
            20, MediaQuery.of(context).padding.top + 12, 20, 40),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            _buildTopNavBar(l10n),
            const SizedBox(height: 20),
            _buildHeroCard(l10n, cardOpacity),
            const SizedBox(height: 20),
            _buildQuickActions(l10n),
            const SizedBox(height: 24),
            _buildLocationSection(l10n),
            const SizedBox(height: 24),
            _buildInputSection(l10n),
            const SizedBox(height: 20),
            _buildSearchButton(l10n),
            const SizedBox(height: 24),
            _buildEmergencyCallsCard(),
            if (_result != null) ...[
              const SizedBox(height: 24),
              _buildResults(),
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
              l10n.emergencyServices,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: _darkText,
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
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEAEFF6)
            .withValues(alpha: cardOpacity.clamp(0.8, 1.0)),
        borderRadius: BorderRadius.circular(28),
        boxShadow: [
          BoxShadow(
            color: Colors.white.withValues(alpha: 0.85),
            offset: const Offset(-6, -6),
            blurRadius: 16,
          ),
          BoxShadow(
            color: const Color(0xFFCDD5E0).withValues(alpha: 0.5),
            offset: const Offset(6, 6),
            blurRadius: 16,
          ),
          BoxShadow(
            color: const Color(0xFFD8DEE8).withValues(alpha: 0.25),
            offset: const Offset(0, 2),
            blurRadius: 6,
            spreadRadius: 1,
          ),
        ],
      ),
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
              border: Border.all(
                  color: Colors.white.withValues(alpha: 0.6), width: 3),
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
                    colors: [Color(0xFFFF6B7A), Color(0xFFE74C5A)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(18),
                  boxShadow: [
                    BoxShadow(
                      color: _emergencyRed.withValues(alpha: 0.45),
                      blurRadius: 18,
                      offset: const Offset(0, 8),
                      spreadRadius: -2,
                    ),
                    BoxShadow(
                      color: _emergencyRed.withValues(alpha: 0.2),
                      blurRadius: 6,
                      offset: const Offset(0, 2),
                    ),
                  ],
                ),
                child: const Icon(Icons.emergency,
                    size: 30, color: Colors.white),
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            l10n.emergencyRecommendation,
            style: const TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
              color: _darkText,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 10),
          Text(
            l10n.emergencyDesc,
            style: const TextStyle(
              color: _labelText,
              fontSize: 14,
              height: 1.5,
            ),
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }

  // ────────── Quick action chips ──────────

  Widget _buildQuickActions(AppLocalizations l10n) {
    final actions = [
      (l10n.imSick, Icons.medical_services_outlined, const Color(0xFFE74C5A)),
      (l10n.phoneLowBattery, Icons.battery_alert_outlined, const Color(0xFFFFA726)),
      (l10n.carNoGas, Icons.local_gas_station_outlined, const Color(0xFF5B7FFF)),
      (l10n.buyMedicine, Icons.medication_outlined, const Color(0xFF4ECDC4)),
    ];

    return Wrap(
      spacing: 10,
      runSpacing: 10,
      children: actions.map((a) {
        return GestureDetector(
          onTap: () {
            _textController.text = a.$1;
            _searchEmergencyServices();
          },
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
            decoration: BoxDecoration(
              color: const Color(0xFFEDF1F7),
              borderRadius: BorderRadius.circular(22),
              boxShadow: _neumorphicShadow(intensity: 0.6),
            ),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Icon(a.$2, size: 20, color: a.$3),
                const SizedBox(width: 8),
                Text(
                  a.$1,
                  style: const TextStyle(
                    fontSize: 14,
                    color: _darkText,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),
        );
      }).toList(),
    );
  }

  // ────────── Location section ──────────

  Widget _buildLocationSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionTitle('当前位置', _emergencyRed),
        const SizedBox(height: 14),
        Container(
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFEEF2F9), Color(0xFFE8EDF5)],
            ),
            borderRadius: BorderRadius.circular(22),
            border: Border.all(
                color: Colors.white.withValues(alpha: 0.5), width: 1.5),
            boxShadow: [
              BoxShadow(
                color: Colors.white.withValues(alpha: 0.8),
                offset: const Offset(-5, -5),
                blurRadius: 12,
              ),
              BoxShadow(
                color: const Color(0xFFCDD5E0).withValues(alpha: 0.5),
                offset: const Offset(5, 5),
                blurRadius: 12,
              ),
            ],
          ),
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
          child: Row(
            children: [
              Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  color: const Color(0xFFFDE8EA),
                  borderRadius: BorderRadius.circular(14),
                  boxShadow: _neumorphicShadow(intensity: 0.3),
                ),
                child: const Icon(Icons.location_on,
                    color: _emergencyRed, size: 24),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('实时坐标',
                        style: TextStyle(fontSize: 12, color: _labelText)),
                    const SizedBox(height: 4),
                    Text(
                      _currentPosition != null
                          ? '${_currentPosition!.latitude.toStringAsFixed(4)}, ${_currentPosition!.longitude.toStringAsFixed(4)}'
                          : '定位中...',
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.bold,
                        color: _darkText,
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
                    color: const Color(0xFFFFF5F5),
                    borderRadius: BorderRadius.circular(20),
                    border: Border.all(
                        color: _emergencyRed.withValues(alpha: 0.25)),
                  ),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.navigation,
                          size: 16, color: _emergencyRed),
                      SizedBox(width: 4),
                      Text('刷新位置',
                          style: TextStyle(
                            fontSize: 13,
                            color: _emergencyRed,
                            fontWeight: FontWeight.w600,
                          )),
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
        _buildSectionTitle('描述您的情况', const Color(0xFFFFA726)),
        const SizedBox(height: 14),
        Container(
          decoration: BoxDecoration(
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFFEEF2F9), Color(0xFFE8EDF5)],
            ),
            borderRadius: BorderRadius.circular(22),
            border: Border.all(
                color: Colors.white.withValues(alpha: 0.5), width: 1.5),
            boxShadow: [
              BoxShadow(
                color: Colors.white.withValues(alpha: 0.8),
                offset: const Offset(-5, -5),
                blurRadius: 12,
              ),
              BoxShadow(
                color: const Color(0xFFCDD5E0).withValues(alpha: 0.5),
                offset: const Offset(5, 5),
                blurRadius: 12,
              ),
              BoxShadow(
                color: const Color(0xFFD5DCE6).withValues(alpha: 0.2),
                offset: const Offset(0, 2),
                blurRadius: 4,
                spreadRadius: 1,
              ),
            ],
          ),
          padding: const EdgeInsets.all(16),
          child: Container(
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
                hintText: l10n.emergencySituationHint,
                hintStyle:
                    const TextStyle(color: Color(0xFFABB8CC), fontSize: 14),
                prefixIcon: const Padding(
                  padding: EdgeInsets.only(left: 14, right: 8, bottom: 40),
                  child: Icon(Icons.error_outline,
                      color: Color(0xFFFFA726), size: 22),
                ),
                prefixIconConstraints: const BoxConstraints(minWidth: 44),
                border: InputBorder.none,
                contentPadding:
                    const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
              ),
            ),
          ),
        ),
      ],
    );
  }

  // ────────── CTA button ──────────

  Widget _buildSearchButton(AppLocalizations l10n) {
    return GestureDetector(
      onTap: _isLoading ? null : _searchEmergencyServices,
      child: Container(
        height: 56,
        decoration: BoxDecoration(
          gradient: _isLoading
              ? LinearGradient(
                  colors: [Colors.grey.shade400, Colors.grey.shade500])
              : const LinearGradient(
                  colors: [Color(0xFFFF6B7A), Color(0xFFCC3344)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
          borderRadius: BorderRadius.circular(28),
          boxShadow: _isLoading
              ? []
              : [
                  BoxShadow(
                    color: _emergencyRed.withValues(alpha: 0.4),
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
              _isLoading ? l10n.searching : l10n.findServices,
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

  // ────────── Emergency calls card ──────────

  Widget _buildEmergencyCallsCard() {
    return Container(
      decoration: BoxDecoration(
        color: const Color(0xFFEDF2F8),
        borderRadius: BorderRadius.circular(20),
        boxShadow: _neumorphicShadow(intensity: 0.7),
      ),
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Text('🚨', style: TextStyle(fontSize: 20)),
              SizedBox(width: 8),
              Text('紧急拨号',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 15,
                    color: _darkText,
                  )),
            ],
          ),
          const SizedBox(height: 16),
          _emergencyCallRow(
            label: '医疗急救',
            number: '120',
            iconBg: const Color(0xFFFDE8EA),
            iconColor: _emergencyRed,
            numberColor: _emergencyRed,
          ),
          const SizedBox(height: 12),
          _emergencyCallRow(
            label: '报警求助',
            number: '110',
            iconBg: const Color(0xFFE8F0FE),
            iconColor: const Color(0xFF5B7FFF),
            numberColor: const Color(0xFF5B7FFF),
          ),
        ],
      ),
    );
  }

  Widget _emergencyCallRow({
    required String label,
    required String number,
    required Color iconBg,
    required Color iconColor,
    required Color numberColor,
  }) {
    return GestureDetector(
      onTap: () async {
        final uri = Uri.parse('tel:$number');
        if (await canLaunchUrl(uri)) {
          await launchUrl(uri);
        }
      },
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 14),
        decoration: BoxDecoration(
          color: const Color(0xFFF5F8FC),
          borderRadius: BorderRadius.circular(16),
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
            Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                color: iconBg,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Icon(Icons.phone_in_talk, color: iconColor, size: 22),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Text(label,
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w500,
                    color: _darkText,
                  )),
            ),
            Text(number,
                style: TextStyle(
                  fontSize: 22,
                  fontWeight: FontWeight.bold,
                  color: numberColor,
                )),
          ],
        ),
      ),
    );
  }

  // ────────── Results ──────────

  Widget _buildResults() {
    final services = _result!['services'] as List? ?? [];
    final scenario = _result!['scenario'] as Map<String, dynamic>?;
    final tips = _result!['emergency_tips'] as List? ?? [];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (scenario != null) ...[
          _buildScenarioCard(scenario),
          const SizedBox(height: 16),
        ],
        if (tips.isNotEmpty) ...[
          _buildTipsCard(tips),
          const SizedBox(height: 16),
        ],
        _buildSectionTitle(
            '找到 ${services.length} 个服务点', const Color(0xFF5B7FFF)),
        const SizedBox(height: 12),
        ...services
            .map((s) => _buildServiceCard(s as Map<String, dynamic>)),
      ],
    );
  }

  Widget _buildScenarioCard(Map<String, dynamic> scenario) {
    final description = scenario['description'] as String?;
    final severity = scenario['severity'] as String?;

    Color accentColor = const Color(0xFFFFA726);
    Color bgColor = const Color(0xFFFFF8EE);
    if (severity == 'high') {
      accentColor = _emergencyRed;
      bgColor = const Color(0xFFFFF0F0);
    } else if (severity == 'low') {
      accentColor = const Color(0xFF34C759);
      bgColor = const Color(0xFFF0FFF4);
    }

    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: bgColor,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: accentColor.withValues(alpha: 0.2)),
        boxShadow: _neumorphicShadow(intensity: 0.4),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(Icons.info_outline, color: accentColor, size: 22),
              const SizedBox(width: 8),
              const Text('场景识别',
                  style: TextStyle(
                      fontWeight: FontWeight.bold, color: _darkText)),
            ],
          ),
          if (description != null) ...[
            const SizedBox(height: 10),
            Text(description,
                style: const TextStyle(
                    fontSize: 14, color: _darkText, height: 1.5)),
          ],
        ],
      ),
    );
  }

  Widget _buildTipsCard(List tips) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: const Color(0xFFFFF8EE),
        borderRadius: BorderRadius.circular(18),
        border:
            Border.all(color: const Color(0xFFFFA726).withValues(alpha: 0.2)),
        boxShadow: _neumorphicShadow(intensity: 0.4),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(Icons.warning_amber_rounded,
                  color: Color(0xFFFFA726), size: 22),
              SizedBox(width: 8),
              Text('重要提示',
                  style: TextStyle(
                      fontWeight: FontWeight.bold, color: _darkText)),
            ],
          ),
          const SizedBox(height: 10),
          ...tips.map((tip) => Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('• ',
                        style: TextStyle(
                            color: Color(0xFFFFA726), fontSize: 14)),
                    Expanded(
                      child: Text(tip.toString(),
                          style: const TextStyle(
                              fontSize: 14,
                              color: _darkText,
                              height: 1.4)),
                    ),
                  ],
                ),
              )),
        ],
      ),
    );
  }

  Widget _buildServiceCard(Map<String, dynamic> service) {
    final name = service['name'] as String;
    final address = service['address'] as String?;
    final distance = service['distance'] as int;
    final tel = service['tel'] as String?;
    final serviceType = service['service_type'] as String?;
    final openStatus = service['open_status'] as Map<String, dynamic>?;
    final reason = service['recommendation_reason'] as String?;

    IconData icon = Icons.place;
    Color iconColor = const Color(0xFF5B7FFF);
    String typeText = '';

    switch (serviceType) {
      case 'hospital':
        icon = Icons.local_hospital;
        iconColor = _emergencyRed;
        typeText = '医院';
        break;
      case 'pharmacy':
        icon = Icons.medication;
        iconColor = const Color(0xFF34C759);
        typeText = '药店';
        break;
      case 'convenience_store':
        icon = Icons.store;
        iconColor = const Color(0xFFFFA726);
        typeText = '便利店';
        break;
      case 'gas_station':
        icon = Icons.local_gas_station;
        iconColor = const Color(0xFF5B7FFF);
        typeText = '加油站';
        break;
    }

    final isOpen = openStatus?['is_open'] == true;

    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFFF2F5FB), Color(0xFFECF0F7)],
        ),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(
            color: Colors.white.withValues(alpha: 0.5), width: 1.2),
        boxShadow: [
          BoxShadow(
            color: Colors.white.withValues(alpha: 0.75),
            offset: const Offset(-4, -4),
            blurRadius: 10,
          ),
          BoxShadow(
            color: const Color(0xFFCDD5E0).withValues(alpha: 0.4),
            offset: const Offset(4, 4),
            blurRadius: 10,
          ),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: iconColor.withValues(alpha: 0.12),
                  borderRadius: BorderRadius.circular(13),
                ),
                child: Icon(icon, color: iconColor, size: 24),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(name,
                        style: const TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                          color: _darkText,
                        )),
                    if (typeText.isNotEmpty)
                      Text(typeText,
                          style: const TextStyle(
                              fontSize: 12, color: _labelText)),
                  ],
                ),
              ),
              Container(
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: isOpen
                      ? const Color(0xFFF0FFF4)
                      : const Color(0xFFF5F5F5),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: isOpen
                        ? const Color(0xFF34C759).withValues(alpha: 0.3)
                        : const Color(0xFFE0E5EE),
                  ),
                ),
                child: Text(
                  isOpen ? '营业中' : '可能未营业',
                  style: TextStyle(
                    color: isOpen
                        ? const Color(0xFF34C759)
                        : const Color(0xFF8E99A8),
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (address != null) ...[
            Row(
              children: [
                const Icon(Icons.location_on,
                    size: 16, color: _labelText),
                const SizedBox(width: 6),
                Expanded(
                    child: Text(address,
                        style: const TextStyle(
                            fontSize: 13, color: Color(0xFF6B7A8D)))),
              ],
            ),
            const SizedBox(height: 6),
          ],
          Row(
            children: [
              const Icon(Icons.directions_walk,
                  size: 16, color: _labelText),
              const SizedBox(width: 6),
              Text('距离 $distance米',
                  style: const TextStyle(
                      fontSize: 13, color: Color(0xFF6B7A8D))),
            ],
          ),
          if (tel != null) ...[
            const SizedBox(height: 6),
            GestureDetector(
              onTap: () async {
                final uri = Uri.parse('tel:$tel');
                if (await canLaunchUrl(uri)) {
                  await launchUrl(uri);
                }
              },
              child: Row(
                children: [
                  const Icon(Icons.phone, size: 16, color: _emergencyRed),
                  const SizedBox(width: 6),
                  Text(tel,
                      style: const TextStyle(
                        fontSize: 13,
                        color: _emergencyRed,
                        fontWeight: FontWeight.w500,
                      )),
                ],
              ),
            ),
          ],
          if (reason != null) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: iconColor.withValues(alpha: 0.06),
                borderRadius: BorderRadius.circular(14),
                border:
                    Border.all(color: iconColor.withValues(alpha: 0.12)),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.auto_awesome,
                      size: 16,
                      color: iconColor.withValues(alpha: 0.7)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(reason,
                        style: const TextStyle(
                          fontSize: 13,
                          color: _darkText,
                          height: 1.4,
                        )),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}
