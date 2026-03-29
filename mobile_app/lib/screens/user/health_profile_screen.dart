import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import '../../l10n/app_localizations.dart';
import '../../services/api_service.dart';
import '../../widgets/liquid_glass.dart';

/// 健康档案设置页面
class HealthProfileScreen extends StatefulWidget {
  const HealthProfileScreen({super.key, this.extra});

  /// 语音助手跳转时传入的今日卡路里等数据，可选展示。
  final Object? extra;

  @override
  State<HealthProfileScreen> createState() => _HealthProfileScreenState();
}

class _HealthProfileScreenState extends State<HealthProfileScreen> {
  final _formKey = GlobalKey<FormState>();
  final _heightController = TextEditingController();
  final _weightController = TextEditingController();
  final _targetCaloriesController = TextEditingController();
  final _healthGoalsController = TextEditingController();
  final _medicalRestrictionsController = TextEditingController();
  final _forbiddenFoodsController = TextEditingController();

  String _gender = 'male';
  String _activityLevel = 'moderate';
  DateTime? _birthDate;

  bool _isLoading = true;
  bool _isSaving = false;

  @override
  void initState() {
    super.initState();
    _loadProfile();
  }

  @override
  void dispose() {
    _heightController.dispose();
    _weightController.dispose();
    _targetCaloriesController.dispose();
    _healthGoalsController.dispose();
    _medicalRestrictionsController.dispose();
    _forbiddenFoodsController.dispose();
    super.dispose();
  }

  Future<void> _loadProfile() async {
    setState(() => _isLoading = true);

    try {
      final apiService = ApiService();
      final profile = await apiService.getHealthProfile();

      if (profile != null && mounted) {
        setState(() {
          if (profile['height_cm'] != null) {
            _heightController.text = profile['height_cm'].toString();
          }
          if (profile['weight_kg'] != null) {
            _weightController.text = profile['weight_kg'].toString();
          }
          if (profile['target_calories'] != null) {
            _targetCaloriesController.text =
                profile['target_calories'].toString();
          } else {
            _targetCaloriesController.clear();
          }
          _healthGoalsController.text = _listToCsv(profile['health_goals']);
          _medicalRestrictionsController.text =
              _listToCsv(profile['medical_restrictions']);
          _forbiddenFoodsController.text = _listToCsv(profile['forbidden_foods']);
          if (profile['gender'] != null) _gender = profile['gender'];
          if (profile['activity_level'] != null) {
            _activityLevel = profile['activity_level'];
          }
          if (profile['birth_date'] != null) {
            try {
              _birthDate = DateTime.parse(profile['birth_date']);
            } catch (_) {
              _birthDate = null;
            }
          }
        });
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.loadFailed(e.toString()))),
        );
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() => _isSaving = true);

    try {
      final apiService = ApiService();
      final result = await apiService.updateHealthProfile(
        heightCm: int.tryParse(_heightController.text),
        weightKg: int.tryParse(_weightController.text),
        gender: _gender,
        birthDate: _birthDate?.toIso8601String().split('T')[0],
        activityLevel: _activityLevel,
        targetCalories: int.tryParse(_targetCaloriesController.text),
        healthGoals: _splitCsv(_healthGoalsController.text),
        medicalRestrictions: _splitCsv(_medicalRestrictionsController.text),
        forbiddenFoods: _splitCsv(_forbiddenFoodsController.text),
      );

      if (result != null && mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.saveSuccess)),
        );
        await _loadProfile();
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.saveFailed(e.toString()))),
        );
      }
    } finally {
      if (mounted) setState(() => _isSaving = false);
    }
  }

  Future<void> _selectBirthDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _birthDate ?? DateTime(1990, 1, 1),
      firstDate: DateTime(1900),
      lastDate: DateTime.now(),
    );
    if (picked != null) setState(() => _birthDate = picked);
  }

  // ────────── Style constants ──────────

  static const _pageBg = Color(0xFFF0F4F8);
  static const _darkText = Color(0xFF1A2B3C);
  static const _labelText = Color(0xFF8E9BB5);

  List<BoxShadow> _neumorphicShadow({double intensity = 1.0}) => [
        BoxShadow(
          color: Colors.white.withValues(alpha: 0.8 * intensity),
          offset: const Offset(-5, -5),
          blurRadius: 12,
        ),
        BoxShadow(
          color: const Color(0xFFCDD5E0).withValues(alpha: 0.5 * intensity),
          offset: const Offset(5, 5),
          blurRadius: 12,
        ),
      ];

  // ────────── Build ──────────

  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;

    if (_isLoading) {
      return Scaffold(
        backgroundColor: _pageBg,
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const CircularProgressIndicator(color: Color(0xFF5B7FFF)),
              const SizedBox(height: 16),
              Text(l10n.healthProfile,
                  style: const TextStyle(color: _labelText)),
            ],
          ),
        ),
      );
    }

    return Scaffold(
      backgroundColor: _pageBg,
      body: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(
            20, MediaQuery.of(context).padding.top + 12, 20, 40),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildTopNav(l10n),
              const SizedBox(height: 24),

              // 基本信息
              _buildSectionTitle(l10n.healthBasicInfo, const Color(0xFF5B7FFF)),
              const SizedBox(height: 14),
              _buildBasicInfoCard(l10n),
              const SizedBox(height: 28),

              // 活动水平
              _buildSectionTitle(l10n.activityLevel, const Color(0xFF34C759)),
              const SizedBox(height: 14),
              _buildActivityCard(l10n),
              const SizedBox(height: 28),

              // 目标设置
              _buildSectionTitle(
                  l10n.targetSettingsOptional, const Color(0xFFFFA726)),
              const SizedBox(height: 14),
              _buildTargetCard(l10n),
              const SizedBox(height: 32),

              // 保存按钮
              _buildSaveButton(l10n),
              const SizedBox(height: 20),
            ],
          ),
        ),
      ),
    );
  }

  // ────────── Top navigation ──────────

  Widget _buildTopNav(AppLocalizations l10n) {
    return Row(
      children: [
        _circleButton(
          icon: Icons.chevron_left_rounded,
          onTap: () => context.pop(),
        ),
        Expanded(
          child: Center(
            child: Text(
              l10n.healthProfile,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: _darkText,
              ),
            ),
          ),
        ),
        _circleButton(
          icon: Icons.save_outlined,
          onTap: _isSaving ? null : _saveProfile,
        ),
      ],
    );
  }

  Widget _circleButton({
    required IconData icon,
    VoidCallback? onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        width: 46,
        height: 46,
        decoration: BoxDecoration(
          color: const Color(0xFFEDF1F7),
          shape: BoxShape.circle,
          boxShadow: _neumorphicShadow(),
        ),
        child: Icon(icon, size: 22, color: const Color(0xFF3A4A5C)),
      ),
    );
  }

  // ────────── Section title ──────────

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

  // ────────── Neumorphic card wrapper ──────────

  Widget _neumorphicCard({required Widget child}) {
    return LiquidGlassCard(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 16),
      borderRadius: 22,
      child: child,
    );
  }

  // ────────── Colored icon box ──────────

  Widget _coloredIcon(IconData icon, Color color) {
    return Container(
      width: 48,
      height: 48,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            Color.lerp(color, Colors.white, 0.15)!,
            color,
          ],
        ),
        borderRadius: BorderRadius.circular(14),
        boxShadow: [
          BoxShadow(
            color: color.withValues(alpha: 0.35),
            blurRadius: 10,
            offset: const Offset(0, 4),
            spreadRadius: -2,
          ),
        ],
      ),
      child: Icon(icon, color: Colors.white, size: 24),
    );
  }

  // ────────── Generic profile row ──────────

  Widget _profileRow({
    required IconData icon,
    required Color iconColor,
    required String label,
    required Widget valueWidget,
    Widget? trailing,
    VoidCallback? onTap,
    bool showDivider = true,
  }) {
    final content = Padding(
      padding: const EdgeInsets.symmetric(vertical: 14),
      child: Row(
        children: [
          _coloredIcon(icon, iconColor),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(label,
                    style: const TextStyle(
                      fontSize: 12,
                      color: _labelText,
                      fontWeight: FontWeight.w500,
                    )),
                const SizedBox(height: 4),
                valueWidget,
              ],
            ),
          ),
          if (trailing != null) trailing,
        ],
      ),
    );

    return Column(
      children: [
        onTap != null
            ? GestureDetector(onTap: onTap, behavior: HitTestBehavior.opaque, child: content)
            : content,
        if (showDivider)
          Divider(
            color: const Color(0xFFE0E5EE).withValues(alpha: 0.6),
            height: 1,
          ),
      ],
    );
  }

  // ────────── Basic info card ──────────

  Widget _buildBasicInfoCard(AppLocalizations l10n) {
    return _neumorphicCard(
      child: Column(
        children: [
          // 身高
          _profileRow(
            icon: Icons.straighten,
            iconColor: const Color(0xFF5B7FFF),
            label: l10n.heightCm,
            valueWidget: _inlineTextField(
              controller: _heightController,
              placeholder: l10n.clickToFill,
              keyboardType: TextInputType.number,
              validator: (v) {
                if (v == null || v.isEmpty) return null;
                final h = int.tryParse(v);
                if (h == null || h < 50 || h > 300) return l10n.invalidHeight;
                return null;
              },
            ),
            trailing: Text(l10n.cmUnitLabel,
                style: const TextStyle(
                    color: _labelText,
                    fontSize: 14,
                    fontWeight: FontWeight.w500)),
          ),

          // 体重
          _profileRow(
            icon: Icons.fitness_center,
            iconColor: const Color(0xFF7C5BFF),
            label: l10n.weightKg,
            valueWidget: _inlineTextField(
              controller: _weightController,
              placeholder: l10n.clickToFill,
              keyboardType: TextInputType.number,
              validator: (v) {
                if (v == null || v.isEmpty) return null;
                final w = int.tryParse(v);
                if (w == null || w < 20 || w > 500) return l10n.invalidWeight;
                return null;
              },
            ),
            trailing: Text(l10n.kgUnitLabel,
                style: const TextStyle(
                    color: _labelText,
                    fontSize: 14,
                    fontWeight: FontWeight.w500)),
          ),

          // 性别
          _profileRow(
            icon: Icons.person_outline,
            iconColor: const Color(0xFF9B6FFF),
            label: l10n.gender,
            onTap: () => _showGenderPicker(l10n),
            valueWidget: Text(
              _gender == 'male' ? l10n.male : l10n.female,
              style: const TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.bold,
                color: _darkText,
              ),
            ),
            trailing: const Icon(Icons.keyboard_arrow_down_rounded,
                color: _labelText, size: 24),
          ),

          // 出生日期
          _profileRow(
            icon: Icons.cake_outlined,
            iconColor: const Color(0xFFE91E63),
            label: l10n.birthDate,
            onTap: _selectBirthDate,
            valueWidget: Text(
              _birthDate != null
                  ? '${_birthDate!.year}-${_birthDate!.month.toString().padLeft(2, '0')}-${_birthDate!.day.toString().padLeft(2, '0')}'
                  : l10n.pleaseSelect,
              style: TextStyle(
                fontSize: 17,
                fontWeight:
                    _birthDate != null ? FontWeight.bold : FontWeight.normal,
                color: _birthDate != null ? _darkText : _labelText,
              ),
            ),
            trailing: const Icon(Icons.keyboard_arrow_down_rounded,
                color: _labelText, size: 24),
            showDivider: false,
          ),
        ],
      ),
    );
  }

  // ────────── Activity level card ──────────

  Widget _buildActivityCard(AppLocalizations l10n) {
    return _neumorphicCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _profileRow(
            icon: Icons.monitor_heart_outlined,
            iconColor: const Color(0xFF34C759),
            label: l10n.activityIntensity,
            onTap: () => _showActivityPicker(l10n),
            valueWidget: Text(
              _getActivityLabel(l10n),
              style: const TextStyle(
                fontSize: 17,
                fontWeight: FontWeight.bold,
                color: _darkText,
              ),
            ),
            trailing: const Icon(Icons.keyboard_arrow_down_rounded,
                color: _labelText, size: 24),
            showDivider: false,
          ),
          Padding(
            padding: const EdgeInsets.only(left: 64, bottom: 12, right: 8),
            child: Text(
              l10n.activityLevelTip,
              style: TextStyle(
                fontSize: 12,
                color: _labelText.withValues(alpha: 0.8),
                height: 1.5,
              ),
            ),
          ),
        ],
      ),
    );
  }

  // ────────── Target card ──────────

  Widget _buildTargetCard(AppLocalizations l10n) {
    return _neumorphicCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _profileRow(
            icon: Icons.local_fire_department,
            iconColor: const Color(0xFFFF7043),
            label: l10n.targetDailyCalories,
            valueWidget: _inlineTextField(
              controller: _targetCaloriesController,
              placeholder: l10n.enterGoalPlaceholder,
              keyboardType: TextInputType.number,
              validator: (v) {
                if (v == null || v.isEmpty) return null;
                final c = int.tryParse(v);
                if (c == null || c < 800 || c > 5000) {
                  return l10n.invalidCalories;
                }
                return null;
              },
            ),
            trailing: const Text('kcal',
                style: TextStyle(
                    color: _labelText,
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    fontStyle: FontStyle.italic)),
            showDivider: false,
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                color: const Color(0xFFFFF8EE),
                borderRadius: BorderRadius.circular(12),
              ),
              child: Row(
                children: [
                  const Icon(Icons.info_outline,
                      size: 18, color: Color(0xFFFFA726)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      l10n.autoCalcTip,
                      style: const TextStyle(
                        fontSize: 12,
                        color: Color(0xFF8B7355),
                        height: 1.4,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
          _profileRow(
            icon: Icons.flag_circle,
            iconColor: const Color(0xFF42A5F5),
            label: l10n.healthGoalsOptional,
            valueWidget: _inlineTextField(
              controller: _healthGoalsController,
              placeholder: l10n.healthGoalsHint,
            ),
          ),
          _profileRow(
            icon: Icons.health_and_safety_outlined,
            iconColor: const Color(0xFFEF5350),
            label: l10n.medicalOptional,
            valueWidget: _inlineTextField(
              controller: _medicalRestrictionsController,
              placeholder: l10n.medicalHint,
            ),
          ),
          _profileRow(
            icon: Icons.sticky_note_2_outlined,
            iconColor: const Color(0xFF7E57C2),
            label: '禁食与备注（可选）',
            valueWidget: _inlineTextField(
              controller: _forbiddenFoodsController,
              placeholder: '如：奶油,酒精,夜宵,辛辣',
            ),
            showDivider: false,
          ),
        ],
      ),
    );
  }

  // ────────── Inline text field (no border) ──────────

  Widget _inlineTextField({
    required TextEditingController controller,
    required String placeholder,
    TextInputType? keyboardType,
    String? Function(String?)? validator,
    int maxLines = 1,
  }) {
    return TextFormField(
      controller: controller,
      keyboardType: keyboardType,
      validator: validator,
      maxLines: maxLines,
      style: const TextStyle(
        fontSize: 17,
        fontWeight: FontWeight.bold,
        color: _darkText,
      ),
      decoration: InputDecoration(
        hintText: placeholder,
        hintStyle: const TextStyle(
          fontSize: 17,
          fontWeight: FontWeight.normal,
          color: _labelText,
        ),
        border: InputBorder.none,
        isDense: true,
        contentPadding: EdgeInsets.zero,
      ),
    );
  }

  // ────────── CTA button ──────────

  Widget _buildSaveButton(AppLocalizations l10n) {
    return GestureDetector(
      onTap: _isSaving ? null : _saveProfile,
      child: Container(
        height: 58,
        decoration: BoxDecoration(
          gradient: _isSaving
              ? LinearGradient(
                  colors: [Colors.grey.shade400, Colors.grey.shade500])
              : const LinearGradient(
                  colors: [Color(0xFF5B8EFF), Color(0xFF7C5BFF)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
          borderRadius: BorderRadius.circular(28),
          boxShadow: _isSaving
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
            if (_isSaving)
              const SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(
                  strokeWidth: 2.5,
                  valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                ),
              )
            else
              const Icon(Icons.check_circle_outline,
                  color: Colors.white, size: 22),
            const SizedBox(width: 10),
            Text(
              _isSaving ? l10n.saving : l10n.saveHealthProfile,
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

  // ────────── Pickers ──────────

  void _showGenderPicker(AppLocalizations l10n) {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return Container(
          decoration: const BoxDecoration(
            color: Color(0xFFF5F8FC),
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 36,
                height: 4,
                decoration: BoxDecoration(
                  color: const Color(0xFFD0D8E4),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              const SizedBox(height: 20),
              Text(l10n.gender,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: _darkText,
                  )),
              const SizedBox(height: 20),
              _genderOption(l10n.male, 'male', ctx),
              const SizedBox(height: 10),
              _genderOption(l10n.female, 'female', ctx),
              const SizedBox(height: 16),
            ],
          ),
        );
      },
    );
  }

  Widget _genderOption(String label, String value, BuildContext ctx) {
    final isSelected = _gender == value;
    return GestureDetector(
      onTap: () {
        setState(() => _gender = value);
        Navigator.pop(ctx);
      },
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 16),
        decoration: BoxDecoration(
          color: isSelected
              ? const Color(0xFF5B7FFF).withValues(alpha: 0.1)
              : const Color(0xFFEDF1F7),
          borderRadius: BorderRadius.circular(16),
          border: isSelected
              ? Border.all(
                  color: const Color(0xFF5B7FFF).withValues(alpha: 0.4),
                  width: 1.5)
              : null,
        ),
        child: Center(
          child: Text(
            label,
            style: TextStyle(
              fontSize: 16,
              fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
              color: isSelected ? const Color(0xFF5B7FFF) : _darkText,
            ),
          ),
        ),
      ),
    );
  }

  void _showActivityPicker(AppLocalizations l10n) {
    final items = [
      ('sedentary', l10n.activitySedentary),
      ('light', l10n.activityLight),
      ('moderate', l10n.activityModerate),
      ('active', l10n.activityActive),
      ('very_active', l10n.activityVeryActive),
    ];

    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (ctx) {
        return Container(
          decoration: const BoxDecoration(
            color: Color(0xFFF5F8FC),
            borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
          ),
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 36,
                height: 4,
                decoration: BoxDecoration(
                  color: const Color(0xFFD0D8E4),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
              const SizedBox(height: 20),
              Text(l10n.activityIntensity,
                  style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: _darkText,
                  )),
              const SizedBox(height: 16),
              ...items.map((item) {
                final isSelected = _activityLevel == item.$1;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: GestureDetector(
                    onTap: () {
                      setState(() => _activityLevel = item.$1);
                      Navigator.pop(ctx);
                    },
                    child: Container(
                      width: double.infinity,
                      padding: const EdgeInsets.symmetric(vertical: 14),
                      decoration: BoxDecoration(
                        color: isSelected
                            ? const Color(0xFF34C759).withValues(alpha: 0.1)
                            : const Color(0xFFEDF1F7),
                        borderRadius: BorderRadius.circular(16),
                        border: isSelected
                            ? Border.all(
                                color: const Color(0xFF34C759)
                                    .withValues(alpha: 0.4),
                                width: 1.5)
                            : null,
                      ),
                      child: Center(
                        child: Text(
                          item.$2,
                          style: TextStyle(
                            fontSize: 15,
                            fontWeight:
                                isSelected ? FontWeight.bold : FontWeight.w500,
                            color: isSelected
                                ? const Color(0xFF34C759)
                                : _darkText,
                          ),
                        ),
                      ),
                    ),
                  ),
                );
              }),
              const SizedBox(height: 8),
            ],
          ),
        );
      },
    );
  }

  String _getActivityLabel(AppLocalizations l10n) {
    switch (_activityLevel) {
      case 'sedentary':
        return l10n.activitySedentary;
      case 'light':
        return l10n.activityLight;
      case 'moderate':
        return l10n.activityModerate;
      case 'active':
        return l10n.activityActive;
      case 'very_active':
        return l10n.activityVeryActive;
      default:
        return l10n.activityModerate;
    }
  }

  static List<String> _splitCsv(String text) {
    final s = text.trim();
    if (s.isEmpty) return <String>[];
    return s
        .split(RegExp(r'[,，、;；\n]+'))
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();
  }

  static String _listToCsv(dynamic value) {
    if (value is List) {
      return value.map((e) => e.toString().trim()).where((e) => e.isNotEmpty).join(',');
    }
    return '';
  }
}
