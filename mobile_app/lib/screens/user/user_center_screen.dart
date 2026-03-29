import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/constants/api_constants.dart';
import '../../services/api_service.dart';
import '../../providers/auth_provider.dart';
import '../../providers/user_provider.dart';
import '../../providers/token_provider.dart';
import '../../l10n/app_localizations.dart';
import '../../widgets/liquid_glass.dart';

class UserCenterScreen extends StatefulWidget {
  const UserCenterScreen({super.key});

  @override
  State<UserCenterScreen> createState() => _UserCenterScreenState();
}

class _UserCenterScreenState extends State<UserCenterScreen> {
  static const _primaryText = Color(0xFF1C1C1E);
  static const _secondaryText = Color(0xFF8E8E93);
  Map<String, dynamic>? _todayCalories;
  Map<String, dynamic>? _healthProfile;
  bool _isHealthLoading = false;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    final userProvider = context.read<UserProvider>();
    final tokenProvider = context.read<TokenProvider>();
    final apiService = ApiService();

    if (mounted) {
      setState(() {
        _isHealthLoading = true;
      });
    }

    await Future.wait([
      userProvider.loadProfile(),
      tokenProvider.loadBalance(),
      tokenProvider.loadRecords(),
      () async {
        final data = await apiService.getTodayCalories();
        if (!mounted) return;
        setState(() {
          _todayCalories = data;
        });
      }(),
      () async {
        final data = await apiService.getHealthProfile();
        if (!mounted) return;
        setState(() {
          _healthProfile = data;
        });
      }(),
    ]);

    if (mounted) {
      setState(() {
        _isHealthLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.watch<UserProvider>();
    final tokenProvider = context.watch<TokenProvider>();
    final authProvider = context.watch<AuthProvider>();
    final profile = userProvider.profile;

    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: RefreshIndicator(
          color: const Color(0xFF007AFF),
          onRefresh: _loadData,
          child: SingleChildScrollView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 32),
            child: Column(
              children: [
                _buildTopBar(context, l10n),
                const SizedBox(height: 20),
                _buildProfileHeader(context, profile, userProvider, l10n),
                const SizedBox(height: 20),
                _buildMenuSection(context, l10n),
                const SizedBox(height: 20),
                _buildTodayNutritionCard(),
                const SizedBox(height: 20),
                _buildHealthProfileSummaryCard(),
                const SizedBox(height: 20),
                _buildTokenCard(context, tokenProvider, profile, l10n),
                const SizedBox(height: 20),
                _buildTokenRecords(context, tokenProvider, l10n),
                const SizedBox(height: 24),
                _buildLogoutButton(context, authProvider, l10n),
              ],
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildTodayNutritionCard() {
    final consumedCalories = _toNum(_todayCalories?['consumed_calories']);
    final targetCalories = _toNum(_todayCalories?['target_calories']);
    final protein = _toNum(_todayCalories?['consumed_protein_g']);
    final carbs = _toNum(_todayCalories?['consumed_carbs_g']);
    final fat = _toNum(_todayCalories?['consumed_fat_g']);
    final progress =
        (targetCalories > 0) ? (consumedCalories / targetCalories).clamp(0.0, 1.0) : 0.0;

    return _elevatedCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(CupertinoIcons.flame_fill, size: 18, color: Color(0xFFFF9500)),
              SizedBox(width: 6),
              Text(
                '今日饮食摄入',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: _primaryText,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (_isHealthLoading)
            const Center(child: CupertinoActivityIndicator())
          else ...[
            Text(
              '热量: ${consumedCalories.toStringAsFixed(0)} / ${targetCalories > 0 ? targetCalories.toStringAsFixed(0) : '--'} kcal',
              style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: _primaryText),
            ),
            const SizedBox(height: 8),
            ClipRRect(
              borderRadius: BorderRadius.circular(8),
              child: LinearProgressIndicator(
                minHeight: 8,
                value: progress,
                backgroundColor: const Color(0xFFF0F1F5),
                valueColor: const AlwaysStoppedAnimation(Color(0xFF34C759)),
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _buildNutrientChip('蛋白质', '${protein.toStringAsFixed(1)}g'),
                _buildNutrientChip('碳水', '${carbs.toStringAsFixed(1)}g'),
                _buildNutrientChip('脂肪', '${fat.toStringAsFixed(1)}g'),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildHealthProfileSummaryCard() {
    final height = _healthProfile?['height_cm'];
    final weight = _healthProfile?['weight_kg'];
    final target = _healthProfile?['target_calories'];
    final bmi = _toNum(_healthProfile?['bmi']);
    final goals = ((_healthProfile?['health_goals'] as List?) ?? []).map((e) => e.toString()).toList();

    return _elevatedCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(CupertinoIcons.heart_fill, size: 18, color: Color(0xFFFF3B30)),
              const SizedBox(width: 6),
              const Text(
                '健康档案摘要',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: _primaryText,
                ),
              ),
              const Spacer(),
              GestureDetector(
                onTap: _openHealthProfileEditor,
                child: Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  decoration: BoxDecoration(
                    color: const Color(0xFFEFF4FF),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(Icons.edit, size: 14, color: Color(0xFF2E5AAC)),
                      SizedBox(width: 4),
                      Text(
                        '修改',
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w700,
                          color: Color(0xFF2E5AAC),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (_isHealthLoading)
            const Center(child: CupertinoActivityIndicator())
          else ...[
            Text(
              '身高/体重: ${height ?? '--'} cm / ${weight ?? '--'} kg',
              style: const TextStyle(fontSize: 14, color: _primaryText),
            ),
            const SizedBox(height: 6),
            Text(
              'BMI: ${bmi > 0 ? bmi.toStringAsFixed(1) : '--'}    目标热量: ${target ?? '--'} kcal',
              style: const TextStyle(fontSize: 14, color: _primaryText),
            ),
            if (goals.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: goals.map((g) => _buildNutrientChip('目标', g)).toList(),
              ),
            ],
            const SizedBox(height: 10),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                onPressed: _openHealthProfileEditor,
                icon: const Icon(Icons.tune, size: 18),
                label: const Text('打开健康档案编辑'),
              ),
            ),
          ],
        ],
      ),
    );
  }

  Future<void> _openHealthProfileEditor() async {
    await context.push('/user/health');
    if (!mounted) return;
    await _loadData();
  }

  Widget _buildNutrientChip(String label, String value) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: const Color(0xFFF5F7FB),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Text(
        '$label: $value',
        style: const TextStyle(fontSize: 12.5, color: _secondaryText, fontWeight: FontWeight.w600),
      ),
    );
  }

  double _toNum(dynamic v) {
    if (v is num) return v.toDouble();
    if (v is String) return double.tryParse(v) ?? 0;
    return 0;
  }

  // ─── Top Bar ───
  Widget _buildTopBar(BuildContext context, AppLocalizations l10n) {
    return SizedBox(
      height: 48,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: GestureDetector(
              onTap: () => context.pop(),
              child: Container(
                width: 48,
                height: 48,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(24),
                  color: const Color(0xFFF2F2F7),
                  border: Border.all(
                    color: const Color(0xFFE5E5EA),
                    width: 1,
                  ),
                ),
                child: const Icon(
                  Icons.arrow_back_ios_new_rounded,
                  color: Color(0xFF007AFF),
                  size: 20,
                ),
              ),
            ),
          ),
          Center(
            child: Text(
              l10n.userCenter,
              style: const TextStyle(
                color: _primaryText,
                fontSize: 20,
                fontWeight: FontWeight.w800,
                letterSpacing: 0.4,
              ),
            ),
          ),
        ],
      ),
    );
  }

  // ─── Profile Header ───
  Widget _buildProfileHeader(
    BuildContext context,
    dynamic profile,
    UserProvider userProvider,
    AppLocalizations l10n,
  ) {
    final displayName = profile?.nickname ?? profile?.username ?? l10n.user;

    return _elevatedCard(
      child: Column(
        children: [
          const SizedBox(height: 4),
          GestureDetector(
            onTap: () => _showAvatarOptions(context, userProvider, l10n),
            child: Container(
              padding: const EdgeInsets.all(4),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    const Color(0xFF9EC2FF).withValues(alpha: 0.80),
                    Colors.white.withValues(alpha: 0.40),
                  ],
                ),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFF6F8CFF).withValues(alpha: 0.22),
                    blurRadius: 20,
                    offset: const Offset(0, 10),
                  ),
                ],
              ),
              child: Container(
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  border: Border.all(
                    color: Colors.white.withValues(alpha: 0.80),
                    width: 1.5,
                  ),
                ),
                child: CircleAvatar(
                  radius: 44,
                  backgroundColor: const Color(0xFFF2F2F7),
                  backgroundImage: _avatarImage(profile),
                  child: _avatarImage(profile) == null
                      ? Text(
                          displayName.substring(0, 1).toUpperCase(),
                          style: const TextStyle(
                            fontSize: 36,
                            fontWeight: FontWeight.w700,
                            color: _secondaryText,
                          ),
                        )
                      : null,
                ),
              ),
            ),
          ),
          const SizedBox(height: 14),
          Text(
            displayName,
            style: const TextStyle(
              fontSize: 22,
              fontWeight: FontWeight.w700,
              color: _primaryText,
            ),
          ),
          if (profile?.email != null &&
              (profile.email as String).isNotEmpty) ...[
            const SizedBox(height: 4),
            Text(
              profile.email as String,
              style: const TextStyle(fontSize: 14, color: _secondaryText),
            ),
          ],
          const SizedBox(height: 18),
          SizedBox(
            width: double.infinity,
            child: CupertinoButton(
              padding: const EdgeInsets.symmetric(vertical: 13),
              color: const Color(0xFF007AFF),
              borderRadius: BorderRadius.circular(16),
              onPressed: () => context.push('/user/edit'),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(CupertinoIcons.pencil,
                      size: 18, color: Colors.white),
                  const SizedBox(width: 6),
                  Text(
                    l10n.editProfile,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      color: Colors.white,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 4),
        ],
      ),
    );
  }

  // ─── Menu Section ───
  Widget _buildMenuSection(BuildContext context, AppLocalizations l10n) {
    final items = [
      _MenuItem(
        icon: CupertinoIcons.time,
        iconBg: const Color(0xFF007AFF),
        title: l10n.travelHistory,
        subtitle: l10n.travelHistoryDesc,
        onTap: () => context.push('/travel/history'),
      ),
      _MenuItem(
        icon: CupertinoIcons.heart_fill,
        iconBg: const Color(0xFFFF3B30),
        title: l10n.healthProfile,
        subtitle: l10n.healthProfileDesc,
        onTap: () => context.push('/user/health'),
      ),
      _MenuItem(
        icon: CupertinoIcons.flame_fill,
        iconBg: const Color(0xFF34C759),
        title: l10n.calorieCalculator,
        subtitle: l10n.calorieCalculatorDesc,
        onTap: () => context.push('/dining/calculator'),
      ),
    ];

    return _elevatedCard(
      padding: EdgeInsets.zero,
      child: Column(
        children: [
          for (int i = 0; i < items.length; i++) ...[
            _buildMenuItem(items[i]),
            if (i < items.length - 1)
              const Divider(
                height: 0.5,
                indent: 74,
                color: Color(0xFFE5E5EA),
              ),
          ],
        ],
      ),
    );
  }

  Widget _buildMenuItem(_MenuItem item) {
    return CupertinoButton(
      padding: EdgeInsets.zero,
      onPressed: item.onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
        child: Row(
          children: [
            Container(
              width: 42,
              height: 42,
              decoration: BoxDecoration(
                color: item.iconBg,
                borderRadius: BorderRadius.circular(12),
                boxShadow: [
                  BoxShadow(
                    color: item.iconBg.withValues(alpha: 0.30),
                    blurRadius: 10,
                    offset: const Offset(0, 4),
                  ),
                ],
              ),
              child: Icon(item.icon, color: Colors.white, size: 22),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    item.title,
                    style: const TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w600,
                      color: _primaryText,
                    ),
                  ),
                  const SizedBox(height: 3),
                  Text(
                    item.subtitle,
                    style: const TextStyle(
                      fontSize: 13,
                      color: _secondaryText,
                    ),
                  ),
                ],
              ),
            ),
            const Icon(
              CupertinoIcons.chevron_right,
              size: 17,
              color: Color(0xFFC7C7CC),
            ),
          ],
        ),
      ),
    );
  }

  // ─── Token Card ───
  Widget _buildTokenCard(
    BuildContext context,
    TokenProvider tokenProvider,
    dynamic profile,
    AppLocalizations l10n,
  ) {
    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(24),
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFFFFB347), Color(0xFFFF6B6B)],
        ),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFFFF6B6B).withValues(alpha: 0.22),
            blurRadius: 20,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      padding: const EdgeInsets.all(22),
      child: Column(
        children: [
          Row(
            children: [
              Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  color: Colors.white.withValues(alpha: 0.25),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: const Icon(CupertinoIcons.bolt_fill,
                    color: Colors.white, size: 24),
              ),
              const Spacer(),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    '${tokenProvider.balance}',
                    style: const TextStyle(
                      fontSize: 38,
                      fontWeight: FontWeight.w800,
                      color: Colors.white,
                    ),
                  ),
                  Text(
                    l10n.tokenBalanceLabel,
                    style: TextStyle(
                      fontSize: 13,
                      color: Colors.white.withValues(alpha: 0.85),
                    ),
                  ),
                ],
              ),
            ],
          ),
          const SizedBox(height: 18),
          SizedBox(
            width: double.infinity,
            child: CupertinoButton(
              padding: const EdgeInsets.symmetric(vertical: 14),
              color: Colors.white.withValues(alpha: 0.28),
              borderRadius: BorderRadius.circular(16),
              onPressed: _handleSignin,
              child: Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  const Icon(CupertinoIcons.add, size: 18, color: Colors.white),
                  const SizedBox(width: 6),
                  Text(
                    l10n.dailySigninReward,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w600,
                      color: Colors.white,
                    ),
                  ),
                ],
              ),
            ),
          ),
          if (profile?.signinStreak != null && profile!.signinStreak > 0) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.20),
                borderRadius: BorderRadius.circular(20),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text('🔥', style: TextStyle(fontSize: 14)),
                  const SizedBox(width: 4),
                  Text(
                    l10n.consecutiveSignin(profile.signinStreak),
                    style: TextStyle(
                      color: Colors.white.withValues(alpha: 0.95),
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }

  // ─── Token Records ───
  Widget _buildTokenRecords(
    BuildContext context,
    TokenProvider tokenProvider,
    AppLocalizations l10n,
  ) {
    return _elevatedCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(CupertinoIcons.doc_text,
                  size: 18, color: _primaryText),
              const SizedBox(width: 6),
              Text(
                l10n.tokenRecords,
                style: const TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: _primaryText,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          if (tokenProvider.isLoading)
            const Padding(
              padding: EdgeInsets.all(24),
              child: Center(child: CupertinoActivityIndicator()),
            )
          else if (tokenProvider.records.isEmpty)
            Padding(
              padding: const EdgeInsets.all(24),
              child: Center(
                child: Text(
                  l10n.noRecords,
                  style: const TextStyle(color: _secondaryText, fontSize: 14),
                ),
              ),
            )
          else
            ...tokenProvider.records.asMap().entries.map((entry) {
              final idx = entry.key;
              final record = entry.value;
              return Column(
                children: [
                  if (idx > 0)
                    const Divider(
                      height: 0.5,
                      color: Color(0xFFE5E5EA),
                    ),
                  _buildRecordItem(context, record, l10n),
                ],
              );
            }),
        ],
      ),
    );
  }

  Widget _buildRecordItem(
      BuildContext context, dynamic record, AppLocalizations l10n) {
    final isIncome = record.isIncome as bool;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Container(
            width: 36,
            height: 36,
            decoration: BoxDecoration(
              color:
                  (isIncome ? const Color(0xFF34C759) : const Color(0xFFFF3B30))
                      .withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Icon(
              isIncome ? CupertinoIcons.add : CupertinoIcons.minus,
              size: 17,
              color:
                  isIncome ? const Color(0xFF34C759) : const Color(0xFFFF3B30),
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _getTokenTypeDisplay(l10n, record.transactionType as String),
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w600,
                    color: _primaryText,
                  ),
                ),
                if (record.description != null)
                  Text(
                    record.description as String,
                    style:
                        const TextStyle(fontSize: 12.5, color: _secondaryText),
                  ),
              ],
            ),
          ),
          Column(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Text(
                '${record.amount > 0 ? '+' : ''}${record.amount}',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: isIncome
                      ? const Color(0xFF34C759)
                      : const Color(0xFFFF3B30),
                ),
              ),
              Text(
                AppLocalizations.of(context)!
                    .balance(record.balanceAfter as int),
                style: const TextStyle(fontSize: 11.5, color: _secondaryText),
              ),
            ],
          ),
        ],
      ),
    );
  }

  // ─── Logout Button ───
  Widget _buildLogoutButton(
    BuildContext context,
    AuthProvider authProvider,
    AppLocalizations l10n,
  ) {
    return _elevatedCard(
      padding: EdgeInsets.zero,
      child: CupertinoButton(
        padding: const EdgeInsets.symmetric(vertical: 15),
        onPressed: () async {
          await authProvider.logout();
          if (context.mounted) context.go('/login');
        },
        child: Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(CupertinoIcons.square_arrow_right,
                size: 18, color: Color(0xFFFF3B30)),
            const SizedBox(width: 6),
            Text(
              l10n.signout,
              style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w600,
                color: Color(0xFFFF3B30),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ─── Elevated Card (matching profile edit screen style) ───
  Widget _elevatedCard({
    required Widget child,
    EdgeInsetsGeometry? padding,
  }) {
    return LiquidGlassCard(
      width: double.infinity,
      padding: padding ?? const EdgeInsets.all(20),
      borderRadius: 24,
      child: child,
    );
  }

  // ─── Helpers ───
  ImageProvider? _avatarImage(dynamic profile) {
    final url = profile?.avatarUrl;
    if (url == null || url.isEmpty) return null;
    return CachedNetworkImageProvider(ApiConstants.staticBaseUrl + url);
  }

  void _showAvatarOptions(
    BuildContext context,
    UserProvider userProvider,
    AppLocalizations l10n,
  ) {
    final url = userProvider.profile?.avatarUrl;
    final hasAvatar = url != null && url.isNotEmpty;
    showCupertinoModalPopup<void>(
      context: context,
      builder: (ctx) => CupertinoActionSheet(
        actions: [
          CupertinoActionSheetAction(
            onPressed: () async {
              await _pickAndUpload(
                  context, ctx, userProvider, l10n, ImageSource.camera);
            },
            child: Text(l10n.takePhoto),
          ),
          CupertinoActionSheetAction(
            onPressed: () async {
              await _pickAndUpload(
                  context, ctx, userProvider, l10n, ImageSource.gallery);
            },
            child: Text(l10n.chooseFromGallery),
          ),
          if (hasAvatar)
            CupertinoActionSheetAction(
              isDestructiveAction: true,
              onPressed: () async {
                await _removeAvatar(context, ctx, userProvider, l10n);
              },
              child: Text(l10n.removeAvatar),
            ),
        ],
        cancelButton: CupertinoActionSheetAction(
          onPressed: () => Navigator.pop(ctx),
          child: Text(l10n.cancel),
        ),
      ),
    );
  }

  Future<void> _pickAndUpload(
    BuildContext screenContext,
    BuildContext sheetContext,
    UserProvider userProvider,
    AppLocalizations l10n,
    ImageSource source,
  ) async {
    final picker = ImagePicker();
    final x =
        await picker.pickImage(source: source, maxWidth: 800, imageQuality: 85);
    if (x == null) return;
    if (sheetContext.mounted) Navigator.pop(sheetContext);
    final ok = await userProvider.uploadAvatar(x);
    if (!screenContext.mounted) return;
    ScaffoldMessenger.of(screenContext).showSnackBar(
      SnackBar(
        content: Text(ok ? l10n.avatarUpdated : l10n.error),
        backgroundColor: ok ? const Color(0xFF34C759) : const Color(0xFFFF3B30),
      ),
    );
    if (ok) _loadData();
  }

  Future<void> _removeAvatar(
    BuildContext screenContext,
    BuildContext sheetContext,
    UserProvider userProvider,
    AppLocalizations l10n,
  ) async {
    if (sheetContext.mounted) Navigator.pop(sheetContext);
    final ok = await userProvider.deleteAvatar();
    if (!screenContext.mounted) return;
    ScaffoldMessenger.of(screenContext).showSnackBar(
      SnackBar(
        content: Text(ok ? l10n.avatarRemoved : l10n.error),
        backgroundColor: ok ? const Color(0xFF34C759) : const Color(0xFFFF3B30),
      ),
    );
    if (ok) _loadData();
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
                l10n.signinSuccess(result['tokens_gained'], result['streak'])),
          ),
        );
        _loadData();
      } else {
        final message = result?['message'] ?? l10n.alreadySignedInToday;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(message)),
        );
      }
    }
  }

  String _getTokenTypeDisplay(AppLocalizations l10n, String type) {
    switch (type) {
      case 'signin':
        return l10n.tokenTypeDailySignin;
      case 'menu_recognition':
        return l10n.tokenTypeMenuRecognition;
      case 'travel_planning':
        return l10n.tokenTypeTravelPlanning;
      case 'gift':
        return l10n.tokenTypeGift;
      default:
        return l10n.tokenTypeOther;
    }
  }
}

class _MenuItem {
  const _MenuItem({
    required this.icon,
    required this.iconBg,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });
  final IconData icon;
  final Color iconBg;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
}
