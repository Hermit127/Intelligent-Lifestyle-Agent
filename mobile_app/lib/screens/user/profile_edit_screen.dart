import 'dart:ui';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../../core/constants/api_constants.dart';
import '../../l10n/app_localizations.dart';
import '../../providers/user_provider.dart';
import '../../widgets/liquid_glass.dart';

/// 编辑档案页面
class ProfileEditScreen extends StatefulWidget {
  const ProfileEditScreen({super.key});

  @override
  State<ProfileEditScreen> createState() => _ProfileEditScreenState();
}

class _ProfileEditScreenState extends State<ProfileEditScreen> {
  final _formKey = GlobalKey<FormState>();
  late TextEditingController _nicknameController;
  late TextEditingController _allergiesController;
  late TextEditingController _preferencesController;

  // 用于显示提取的关键词
  Set<String> _extractedAllergies = {};
  Set<String> _extractedPreferences = {};

  // 关键词映射表（用于识别）
  final Map<String, List<String>> _allergyKeywords = {
    'seafood': ['海鲜', '海产', '鱼', '虾', '蟹', 'seafood', 'fish', 'shrimp', 'crab'],
    'peanuts': ['花生', 'peanuts', 'peanut'],
    'gluten': ['麸质', '面筋', 'gluten'],
    'eggs': ['鸡蛋', '蛋', 'eggs', 'egg'],
    'dairy': ['乳制品', '牛奶', '奶', 'dairy', 'milk'],
    'nuts': ['坚果', 'nuts', 'nut'],
    'soy': ['大豆', '豆', 'soy'],
  };

  final Map<String, List<String>> _preferenceKeywords = {
    'vegetarian': ['素食', '不吃肉', 'vegetarian'],
    'lowsugar': ['低糖', '控糖', '少糖', 'low sugar'],
    'lowfat': ['低脂', '少油', 'low fat'],
    'lowsalt': ['低盐', '少盐', 'low salt'],
    'highprotein': ['高蛋白', 'high protein'],
    'nospicy': ['不辣', '清淡', 'no spicy'],
  };

  @override
  void initState() {
    super.initState();
    final profile = context.read<UserProvider>().profile;
    _nicknameController = TextEditingController(text: profile?.nickname ?? '');

    // 初始化过敏源和饮食偏好
    _extractedAllergies = Set.from(profile?.allergies ?? []);
    _extractedPreferences = Set.from(profile?.dietaryPreferences ?? []);

    // 初始化控制器，暂时为空，在 didChangeDependencies 中设置文本
    _allergiesController = TextEditingController();
    _preferencesController = TextEditingController();

    _allergiesController.addListener(_extractAllergies);
    _preferencesController.addListener(_extractPreferences);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();

    if (_allergiesController.text.isEmpty && _extractedAllergies.isNotEmpty) {
      final l10n = AppLocalizations.of(context)!;
      _allergiesController.text = _extractedAllergies
          .map((key) => _getAllergyLabel(l10n, key))
          .join('、');
    }

    if (_preferencesController.text.isEmpty &&
        _extractedPreferences.isNotEmpty) {
      final l10n = AppLocalizations.of(context)!;
      _preferencesController.text = _extractedPreferences
          .map((key) => _getPreferenceLabel(l10n, key))
          .join('、');
    }
  }

  @override
  void dispose() {
    _nicknameController.dispose();
    _allergiesController.dispose();
    _preferencesController.dispose();
    super.dispose();
  }

  /// 从输入文本中提取过敏源关键词
  void _extractAllergies() {
    final text = _allergiesController.text.toLowerCase();
    final extracted = <String>{};

    _allergyKeywords.forEach((key, keywords) {
      for (final keyword in keywords) {
        if (text.contains(keyword.toLowerCase())) {
          extracted.add(key);
          break;
        }
      }
    });

    if (extracted.toString() != _extractedAllergies.toString()) {
      setState(() {
        _extractedAllergies = extracted;
      });
    }
  }

  /// 从输入文本中提取饮食偏好关键词
  void _extractPreferences() {
    final text = _preferencesController.text.toLowerCase();
    final extracted = <String>{};

    _preferenceKeywords.forEach((key, keywords) {
      for (final keyword in keywords) {
        if (text.contains(keyword.toLowerCase())) {
          extracted.add(key);
          break;
        }
      }
    });

    if (extracted.toString() != _extractedPreferences.toString()) {
      setState(() {
        _extractedPreferences = extracted;
      });
    }
  }

  ImageProvider? _avatarImageProvider(dynamic profile) {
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

    showModalBottomSheet<void>(
      context: context,
      backgroundColor: Colors.transparent,
      barrierColor: Colors.black.withValues(alpha: 0.28),
      builder: (ctx) => Padding(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(30),
          child: BackdropFilter(
            filter: ImageFilter.blur(sigmaX: 24, sigmaY: 24),
            child: Container(
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(30),
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    Colors.white.withValues(alpha: 0.30),
                    Colors.white.withValues(alpha: 0.14),
                  ],
                ),
                border: Border.all(
                  color: Colors.white.withValues(alpha: 0.28),
                ),
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.18),
                    blurRadius: 28,
                    offset: const Offset(0, 16),
                  ),
                ],
              ),
              child: SafeArea(
                top: false,
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    _buildSheetAction(
                      icon: Icons.camera_alt_rounded,
                      label: l10n.takePhoto,
                      accentColor: const Color(0xFF5A8CFF),
                      onTap: () async {
                        await _pickAndUpload(
                          context,
                          ctx,
                          userProvider,
                          l10n,
                          ImageSource.camera,
                        );
                      },
                    ),
                    _buildSheetDivider(),
                    _buildSheetAction(
                      icon: Icons.photo_library_rounded,
                      label: l10n.chooseFromGallery,
                      accentColor: const Color(0xFF6E86FF),
                      onTap: () async {
                        await _pickAndUpload(
                          context,
                          ctx,
                          userProvider,
                          l10n,
                          ImageSource.gallery,
                        );
                      },
                    ),
                    if (hasAvatar) ...[
                      _buildSheetDivider(),
                      _buildSheetAction(
                        icon: Icons.delete_outline_rounded,
                        label: l10n.removeAvatar,
                        accentColor: const Color(0xFFFF6B6B),
                        onTap: () async {
                          await _removeAvatar(context, ctx, userProvider, l10n);
                        },
                      ),
                    ],
                    _buildSheetDivider(),
                    _buildSheetAction(
                      icon: Icons.close_rounded,
                      label: l10n.cancel,
                      accentColor: Colors.white70,
                      onTap: () => Navigator.pop(ctx),
                    ),
                  ],
                ),
              ),
            ),
          ),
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
    final x = await picker.pickImage(
      source: source,
      maxWidth: 800,
      imageQuality: 85,
    );
    if (x == null) return;
    if (sheetContext.mounted) Navigator.pop(sheetContext);
    final ok = await userProvider.uploadAvatar(x);
    if (!screenContext.mounted) return;
    ScaffoldMessenger.of(screenContext).showSnackBar(
      SnackBar(
        content: Text(ok ? l10n.avatarUpdated : l10n.error),
        backgroundColor: ok ? Colors.green : Colors.red,
      ),
    );
    if (ok) setState(() {});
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
        backgroundColor: ok ? Colors.green : Colors.red,
      ),
    );
    if (ok) setState(() {});
  }

  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) return;

    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.read<UserProvider>();
    final success = await userProvider.updateProfile(
      nickname: _nicknameController.text.trim().isNotEmpty
          ? _nicknameController.text.trim()
          : null,
      allergies: _extractedAllergies.toList(),
      dietaryPreferences: _extractedPreferences.toList(),
    );

    if (mounted) {
      if (success) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(l10n.saveSuccess)));
        context.pop();
      } else {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(l10n.error)));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.watch<UserProvider>();

    return Scaffold(
      backgroundColor: Colors.white,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 132),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _buildTopBar(context, l10n, userProvider),
                const SizedBox(height: 26),
                _buildAvatarSection(userProvider, l10n),
                const SizedBox(height: 30),
                _buildBasicInfoSection(l10n),
                const SizedBox(height: 26),
                _buildAllergiesSection(l10n),
                const SizedBox(height: 26),
                _buildPreferencesSection(l10n),
                const SizedBox(height: 34),
                _buildPrimarySaveButton(userProvider, l10n),
              ],
            ),
          ),
        ),
      ),
    );
  }

  static const _primaryText = Color(0xFF1C1C1E);
  static const _secondaryText = Color(0xFF8E8E93);

  Widget _buildTopBar(
    BuildContext context,
    AppLocalizations l10n,
    UserProvider userProvider,
  ) {
    return SizedBox(
      height: 56,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Align(
            alignment: Alignment.centerLeft,
            child: _buildGlassButton(
              onTap: () => context.pop(),
              borderRadius: 28,
              padding: EdgeInsets.zero,
              child: const SizedBox(
                width: 56,
                height: 56,
                child: Icon(
                  Icons.arrow_back_ios_new_rounded,
                  color: Color(0xFF007AFF),
                  size: 22,
                ),
              ),
            ),
          ),
          Center(
            child: Text(
              l10n.editProfile,
              style: const TextStyle(
                color: _primaryText,
                fontSize: 20,
                fontWeight: FontWeight.w800,
                letterSpacing: 0.4,
              ),
            ),
          ),
          Align(
            alignment: Alignment.centerRight,
            child: _buildGlassButton(
              onTap: userProvider.isLoading ? null : _saveProfile,
              borderRadius: 24,
              padding: EdgeInsets.zero,
              child: SizedBox(
                width: 88,
                height: 44,
                child: Center(
                  child: Text(
                    l10n.save,
                    style: const TextStyle(
                      color: Color(0xFF007AFF),
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildAvatarSection(
    UserProvider userProvider,
    AppLocalizations l10n,
  ) {
    final profile = userProvider.profile;
    final avatar = _avatarImageProvider(profile);

    return Column(
      children: [
        Stack(
          clipBehavior: Clip.none,
          children: [
            Container(
              width: 172,
              height: 172,
              padding: const EdgeInsets.all(7),
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                gradient: LinearGradient(
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                  colors: [
                    const Color(0xFF9EC2FF).withValues(alpha: 0.95),
                    Colors.white.withValues(alpha: 0.42),
                  ],
                ),
                boxShadow: [
                  BoxShadow(
                    color: const Color(0xFF6F8CFF).withValues(alpha: 0.38),
                    blurRadius: 34,
                    offset: const Offset(0, 18),
                  ),
                ],
              ),
              child: Container(
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: Colors.white.withValues(alpha: 0.18),
                  border: Border.all(
                    color: Colors.white.withValues(alpha: 0.72),
                    width: 1.2,
                  ),
                ),
                child: CircleAvatar(
                  radius: 74,
                  backgroundColor: Colors.white.withValues(alpha: 0.90),
                  backgroundImage: avatar,
                  child: avatar == null
                      ? Text(
                          _avatarPlaceholder(profile),
                          style: const TextStyle(
                            fontSize: 54,
                            fontWeight: FontWeight.w700,
                            color: Color(0xFF9AA7C0),
                          ),
                        )
                      : null,
                ),
              ),
            ),
            Positioned(
              right: 4,
              bottom: 10,
              child: GestureDetector(
                onTap: () => _showAvatarOptions(context, userProvider, l10n),
                child: Container(
                  width: 64,
                  height: 64,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: const LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [Color(0xFF6B9BFF), Color(0xFF4D76FF)],
                    ),
                    border: Border.all(
                      color: Colors.white.withValues(alpha: 0.62),
                      width: 2,
                    ),
                    boxShadow: [
                      BoxShadow(
                        color: const Color(0xFF4D76FF).withValues(alpha: 0.42),
                        blurRadius: 22,
                        offset: const Offset(0, 12),
                      ),
                    ],
                  ),
                  child: const Icon(
                    Icons.camera_alt_rounded,
                    color: Colors.white,
                    size: 30,
                  ),
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 18),
        const Text(
          '点击图标更换头像',
          style: TextStyle(
            color: _secondaryText,
            fontSize: 16,
            fontWeight: FontWeight.w500,
          ),
        ),
      ],
    );
  }

  Widget _buildBasicInfoSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader(
          icon: Icons.info_outline_rounded,
          accentColor: const Color(0xFF4E86FF),
          title: l10n.basicInfo,
        ),
        const SizedBox(height: 14),
        _buildNicknameField(l10n),
      ],
    );
  }

  Widget _buildAllergiesSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader(
          icon: Icons.error_outline_rounded,
          accentColor: const Color(0xFFFF6B6B),
          title: l10n.allergiesLabel,
          description: '请输入您的过敏源，系统会自动识别（如：海鲜、花生、鸡蛋等）',
        ),
        const SizedBox(height: 14),
        _buildGlassInputShell(
          icon: Icons.warning_amber_rounded,
          accentColor: const Color(0xFFFF6B6B),
          minHeight: 164,
          multiline: true,
          child: TextField(
            controller: _allergiesController,
            minLines: 4,
            maxLines: 5,
            style: const TextStyle(
              color: _primaryText,
              fontSize: 17,
              height: 1.5,
              fontWeight: FontWeight.w500,
            ),
            cursorColor: const Color(0xFF007AFF),
            decoration: InputDecoration(
              hintText: '例如：海鲜、花生、鸡蛋',
              hintStyle: TextStyle(
                color: _secondaryText.withValues(alpha: 0.72),
                fontSize: 17,
              ),
              filled: false,
              border: InputBorder.none,
              enabledBorder: InputBorder.none,
              focusedBorder: InputBorder.none,
              disabledBorder: InputBorder.none,
              errorBorder: InputBorder.none,
              focusedErrorBorder: InputBorder.none,
              isCollapsed: true,
            ),
          ),
        ),
        if (_extractedAllergies.isNotEmpty) ...[
          const SizedBox(height: 14),
          _buildDetectedChips(
            title: '已识别内容',
            accentColor: const Color(0xFFFF6B6B),
            values: _extractedAllergies,
            labelBuilder: (key) => _getAllergyLabel(l10n, key),
          ),
        ],
      ],
    );
  }

  Widget _buildPreferencesSection(AppLocalizations l10n) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _buildSectionHeader(
          icon: Icons.restaurant_outlined,
          accentColor: const Color(0xFF4CD97B),
          title: l10n.preferencesLabel,
          description: '请输入您的饮食偏好，系统会自动识别（如：素食、低糖、高蛋白等）',
        ),
        const SizedBox(height: 14),
        _buildGlassInputShell(
          icon: Icons.restaurant_menu_rounded,
          accentColor: const Color(0xFF4CD97B),
          minHeight: 164,
          multiline: true,
          child: TextField(
            controller: _preferencesController,
            minLines: 4,
            maxLines: 5,
            style: const TextStyle(
              color: _primaryText,
              fontSize: 17,
              height: 1.5,
              fontWeight: FontWeight.w500,
            ),
            cursorColor: const Color(0xFF007AFF),
            decoration: InputDecoration(
              hintText: '例如：素食、低糖、高蛋白',
              hintStyle: TextStyle(
                color: _secondaryText.withValues(alpha: 0.72),
                fontSize: 17,
              ),
              filled: false,
              border: InputBorder.none,
              enabledBorder: InputBorder.none,
              focusedBorder: InputBorder.none,
              disabledBorder: InputBorder.none,
              errorBorder: InputBorder.none,
              focusedErrorBorder: InputBorder.none,
              isCollapsed: true,
            ),
          ),
        ),
        if (_extractedPreferences.isNotEmpty) ...[
          const SizedBox(height: 14),
          _buildDetectedChips(
            title: '已识别内容',
            accentColor: const Color(0xFF4CD97B),
            values: _extractedPreferences,
            labelBuilder: (key) => _getPreferenceLabel(l10n, key),
          ),
        ],
      ],
    );
  }

  Widget _buildSectionHeader({
    required IconData icon,
    required Color accentColor,
    required String title,
    String? description,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Container(
              width: 52,
              height: 52,
              decoration: BoxDecoration(
                color: accentColor.withValues(alpha: 0.96),
                borderRadius: BorderRadius.circular(16),
                boxShadow: [
                  BoxShadow(
                    color: accentColor.withValues(alpha: 0.34),
                    blurRadius: 16,
                    offset: const Offset(0, 8),
                  ),
                ],
              ),
              child: Icon(icon, color: Colors.white, size: 28),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Text(
                title,
                style: const TextStyle(
                  color: _primaryText,
                  fontSize: 19,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ),
          ],
        ),
        if (description != null && description.isNotEmpty) ...[
          const SizedBox(height: 12),
          Text(
            description,
            style: const TextStyle(
              color: _secondaryText,
              fontSize: 15,
              height: 1.55,
              fontWeight: FontWeight.w500,
            ),
          ),
        ],
      ],
    );
  }

  Widget _buildNicknameField(AppLocalizations l10n) {
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(30),
        color: Colors.white,
        border: Border.all(
          color: const Color(0xFFE8E8ED),
          width: 1.2,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 18,
            offset: const Offset(0, 6),
          ),
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 4,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Container(
        constraints: const BoxConstraints(minHeight: 54),
        padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(22),
          color: const Color(0xFFF5F5FA),
        ),
        child: Row(
          children: [
            const Icon(
              Icons.person_outline_rounded,
              color: _secondaryText,
              size: 24,
            ),
            const SizedBox(width: 14),
            Expanded(
              child: TextFormField(
                controller: _nicknameController,
                style: const TextStyle(
                  color: _primaryText,
                  fontSize: 17,
                  fontWeight: FontWeight.w600,
                ),
                cursorColor: const Color(0xFF007AFF),
                decoration: InputDecoration(
                  hintText: '请输入新昵称',
                  hintStyle: TextStyle(
                    color: _secondaryText.withValues(alpha: 0.72),
                    fontSize: 17,
                    fontWeight: FontWeight.w500,
                  ),
                  filled: false,
                  border: InputBorder.none,
                  enabledBorder: InputBorder.none,
                  focusedBorder: InputBorder.none,
                  disabledBorder: InputBorder.none,
                  errorBorder: InputBorder.none,
                  focusedErrorBorder: InputBorder.none,
                  isCollapsed: true,
                  errorStyle: const TextStyle(
                    color: Color(0xFFFF3B30),
                    fontWeight: FontWeight.w600,
                  ),
                ),
                validator: (value) {
                  if (value != null && value.length > 20) {
                    return l10n.pleaseEnterNickname;
                  }
                  return null;
                },
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildGlassInputShell({
    required IconData icon,
    required Color accentColor,
    required Widget child,
    required double minHeight,
    bool multiline = false,
  }) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(28),
        color: Colors.white,
        border: Border.all(
          color: const Color(0xFFE8E8ED),
          width: 1.2,
        ),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.06),
            blurRadius: 18,
            offset: const Offset(0, 6),
          ),
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.03),
            blurRadius: 4,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Container(
        constraints: BoxConstraints(minHeight: minHeight - 28),
        padding: EdgeInsets.fromLTRB(
          18,
          multiline ? 18 : 14,
          18,
          multiline ? 16 : 14,
        ),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(18),
          color: const Color(0xFFF5F5FA),
        ),
        child: Row(
          crossAxisAlignment:
              multiline ? CrossAxisAlignment.start : CrossAxisAlignment.center,
          children: [
            Padding(
              padding: EdgeInsets.only(top: multiline ? 2 : 0),
              child: Icon(
                icon,
                color: accentColor,
                size: multiline ? 26 : 24,
              ),
            ),
            const SizedBox(width: 14),
            Expanded(child: child),
          ],
        ),
      ),
    );
  }

  Widget _buildDetectedChips({
    required String title,
    required Color accentColor,
    required Iterable<String> values,
    required String Function(String key) labelBuilder,
  }) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          title,
          style: const TextStyle(
            color: _secondaryText,
            fontSize: 13,
            fontWeight: FontWeight.w700,
          ),
        ),
        const SizedBox(height: 10),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: values.map((key) {
            return LiquidGlassPill(
              fillOpacity: 0.16,
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.check_rounded, size: 16, color: accentColor),
                  const SizedBox(width: 6),
                  Text(
                    labelBuilder(key),
                    style: const TextStyle(
                      color: _primaryText,
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
            );
          }).toList(),
        ),
      ],
    );
  }

  Widget _buildPrimarySaveButton(
    UserProvider userProvider,
    AppLocalizations l10n,
  ) {
    final isLoading = userProvider.isLoading;

    return Container(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(30),
        gradient: const LinearGradient(
          begin: Alignment.centerLeft,
          end: Alignment.centerRight,
          colors: [Color(0xFF4C8DFF), Color(0xFF635BFF)],
        ),
        boxShadow: [
          BoxShadow(
            color: const Color(0xFF5A6BFF).withValues(alpha: 0.42),
            blurRadius: 30,
            offset: const Offset(0, 16),
          ),
        ],
      ),
      child: TextButton.icon(
        onPressed: isLoading ? null : _saveProfile,
        style: TextButton.styleFrom(
          foregroundColor: Colors.white,
          disabledForegroundColor: Colors.white.withValues(alpha: 0.82),
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 22),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(30),
          ),
        ),
        icon: isLoading
            ? const SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(
                  strokeWidth: 2.4,
                  valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                ),
              )
            : const Icon(Icons.check_circle_outline_rounded, size: 28),
        label: Text(
          isLoading ? l10n.saving : l10n.saveSettings,
          style: const TextStyle(
            fontSize: 19,
            fontWeight: FontWeight.w800,
            letterSpacing: 0.2,
          ),
        ),
      ),
    );
  }

  Widget _buildGlassButton({
    required Widget child,
    required VoidCallback? onTap,
    required EdgeInsetsGeometry padding,
    required double borderRadius,
  }) {
    return Opacity(
      opacity: onTap == null ? 0.56 : 1,
      child: GestureDetector(
        onTap: onTap,
        child: Container(
          padding: padding,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(borderRadius),
            color: const Color(0xFFF2F2F7),
            border: Border.all(
              color: const Color(0xFFE5E5EA),
              width: 1,
            ),
          ),
          child: child,
        ),
      ),
    );
  }

  Widget _buildSheetAction({
    required IconData icon,
    required String label,
    required Color accentColor,
    required VoidCallback onTap,
  }) {
    return ListTile(
      contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 4),
      onTap: onTap,
      leading: Container(
        width: 42,
        height: 42,
        decoration: BoxDecoration(
          color: accentColor.withValues(alpha: 0.16),
          borderRadius: BorderRadius.circular(14),
        ),
        child: Icon(icon, color: accentColor, size: 22),
      ),
      title: Text(
        label,
        style: const TextStyle(
          color: Colors.white,
          fontWeight: FontWeight.w700,
          fontSize: 16,
        ),
      ),
      trailing: Icon(
        Icons.chevron_right_rounded,
        color: Colors.white.withValues(alpha: 0.62),
      ),
    );
  }

  Widget _buildSheetDivider() {
    return Divider(
      height: 0,
      thickness: 0.6,
      color: Colors.white.withValues(alpha: 0.14),
      indent: 78,
      endIndent: 18,
    );
  }

  String _avatarPlaceholder(dynamic profile) {
    final nickname = (profile?.nickname as String?)?.trim();
    if (nickname != null && nickname.isNotEmpty) {
      return nickname.substring(0, 1).toUpperCase();
    }

    final username = (profile?.username as String?)?.trim();
    if (username != null && username.isNotEmpty) {
      return username.substring(0, 1).toUpperCase();
    }

    return 'U';
  }

  String _getAllergyLabel(AppLocalizations l10n, String key) {
    switch (key) {
      case 'seafood':
        return l10n.allergySeafood;
      case 'peanuts':
        return l10n.allergyPeanuts;
      case 'gluten':
        return l10n.allergyGluten;
      case 'eggs':
        return l10n.allergyEggs;
      case 'dairy':
        return l10n.allergyDairy;
      case 'nuts':
        return l10n.allergyNuts;
      case 'soy':
        return l10n.allergySoy;
      default:
        return key;
    }
  }

  String _getPreferenceLabel(AppLocalizations l10n, String key) {
    switch (key) {
      case 'vegetarian':
        return l10n.prefVegetarian;
      case 'lowsugar':
        return l10n.prefLowSugar;
      case 'lowfat':
        return l10n.prefLowFat;
      case 'lowsalt':
        return l10n.prefLowSalt;
      case 'highprotein':
        return l10n.prefHighProtein;
      case 'nospicy':
        return l10n.prefNoSpicy;
      default:
        return key;
    }
  }
}
