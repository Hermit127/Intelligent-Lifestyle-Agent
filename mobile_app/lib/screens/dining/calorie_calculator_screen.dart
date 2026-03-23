import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../l10n/app_localizations.dart';
import '../../services/api_service.dart';
import '../../providers/ui_settings_provider.dart';
import '../../providers/user_provider.dart';

/// 卡路里计算器页面
class CalorieCalculatorScreen extends StatefulWidget {
  const CalorieCalculatorScreen({super.key});

  @override
  State<CalorieCalculatorScreen> createState() =>
      _CalorieCalculatorScreenState();
}

class _CalorieCalculatorScreenState extends State<CalorieCalculatorScreen> {
  final _formKey = GlobalKey<FormState>();
  final _heightController = TextEditingController();
  final _weightController = TextEditingController();
  final _ageController = TextEditingController();

  String _gender = 'male';
  String _activityLevel = 'moderate';

  Map<String, dynamic>? _result;
  bool _isCalculating = false;

  @override
  void dispose() {
    _heightController.dispose();
    _weightController.dispose();
    _ageController.dispose();
    super.dispose();
  }

  Future<void> _calculate() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() => _isCalculating = true);

    try {
      final apiService = ApiService();
      final result = await apiService.calculateCalories(
        heightCm: int.parse(_heightController.text),
        weightKg: int.parse(_weightController.text),
        gender: _gender,
        age: int.parse(_ageController.text),
        activityLevel: _activityLevel,
      );

      if (result != null) setState(() => _result = result);
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.calculationFailed(e.toString()))),
        );
      }
    } finally {
      if (mounted) setState(() => _isCalculating = false);
    }
  }

  Future<void> _saveToProfile() async {
    if (!_formKey.currentState!.validate()) return;

    try {
      final apiService = ApiService();
      final birthYear = DateTime.now().year - int.parse(_ageController.text);

      await apiService.updateHealthProfile(
        heightCm: int.parse(_heightController.text),
        weightKg: int.parse(_weightController.text),
        gender: _gender,
        birthDate: '$birthYear-01-01',
        activityLevel: _activityLevel,
      );

      if (mounted) {
        context.read<UserProvider>().loadProfile();
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.savedToProfile)),
        );
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.saveFailed(e.toString()))),
        );
      }
    }
  }

  // ────────── Style helpers ──────────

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

  Widget _neumorphicCard({required Widget child}) {
    return Container(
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
      padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 16),
      child: child,
    );
  }

  Widget _coloredIcon(IconData icon, Color color) {
    return Container(
      width: 48,
      height: 48,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color.lerp(color, Colors.white, 0.15)!, color],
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
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _buildTopNav(l10n),
              const SizedBox(height: 20),
              _buildHeroCard(l10n, cardOpacity),
              const SizedBox(height: 24),
              _buildInputCard(l10n),
              const SizedBox(height: 28),
              _buildCalculateButton(l10n),
              const SizedBox(height: 24),
              if (_result != null) ...[
                _buildResults(l10n),
                const SizedBox(height: 24),
              ],
              _buildTipCard(),
              const SizedBox(height: 20),
            ],
          ),
        ),
      ),
    );
  }

  // ────────── Top nav ──────────

  Widget _buildTopNav(AppLocalizations l10n) {
    return Row(
      children: [
        GestureDetector(
          onTap: () => context.pop(),
          child: Container(
            width: 46,
            height: 46,
            decoration: BoxDecoration(
              color: const Color(0xFFEDF1F7),
              shape: BoxShape.circle,
              boxShadow: _neumorphicShadow(),
            ),
            child: const Icon(Icons.chevron_left_rounded,
                size: 26, color: Color(0xFF3A4A5C)),
          ),
        ),
        Expanded(
          child: Center(
            child: Text(
              l10n.calorieCalculator,
              style: const TextStyle(
                fontSize: 18,
                fontWeight: FontWeight.bold,
                color: _darkText,
              ),
            ),
          ),
        ),
        if (_result != null)
          GestureDetector(
            onTap: _saveToProfile,
            child: Container(
              width: 46,
              height: 46,
              decoration: BoxDecoration(
                color: const Color(0xFFEDF1F7),
                shape: BoxShape.circle,
                boxShadow: _neumorphicShadow(),
              ),
              child: const Icon(Icons.save_outlined,
                  size: 22, color: Color(0xFF3A4A5C)),
            ),
          )
        else
          const SizedBox(width: 46),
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
                  ],
                ),
                child: const Icon(Icons.calculate_outlined,
                    size: 30, color: Colors.white),
              ),
            ),
          ),
          const SizedBox(height: 24),
          Text(
            l10n.calorieCalculatorTitle,
            style: const TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
              color: _darkText,
              letterSpacing: 0.5,
            ),
          ),
          const SizedBox(height: 10),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
            decoration: BoxDecoration(
              color: const Color(0xFFE0E6F0),
              borderRadius: BorderRadius.circular(14),
            ),
            child: Text(
              l10n.bmrFormula,
              style: const TextStyle(
                color: _labelText,
                fontSize: 12,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }

  // ────────── Input card ──────────

  Widget _buildInputCard(AppLocalizations l10n) {
    return _neumorphicCard(
      child: Column(
        children: [
          _inputRow(
            icon: Icons.straighten,
            iconColor: const Color(0xFF5B7FFF),
            label: l10n.heightCm,
            child: _inlineField(
              controller: _heightController,
              placeholder: '填写身高',
              validator: (v) {
                if (v == null || v.isEmpty) return l10n.pleaseEnterHeight;
                final h = int.tryParse(v);
                if (h == null || h < 50 || h > 300) return l10n.invalidHeight;
                return null;
              },
            ),
            trailing: const Text('厘米',
                style: TextStyle(
                    color: _labelText,
                    fontSize: 14,
                    fontWeight: FontWeight.w500)),
          ),
          _inputRow(
            icon: Icons.fitness_center,
            iconColor: const Color(0xFF7C5BFF),
            label: l10n.weightKg,
            child: _inlineField(
              controller: _weightController,
              placeholder: '填写体重',
              validator: (v) {
                if (v == null || v.isEmpty) return l10n.pleaseEnterWeight;
                final w = int.tryParse(v);
                if (w == null || w < 20 || w > 500) return l10n.invalidWeight;
                return null;
              },
            ),
            trailing: const Text('公斤',
                style: TextStyle(
                    color: _labelText,
                    fontSize: 14,
                    fontWeight: FontWeight.w500)),
          ),
          _inputRow(
            icon: Icons.cake_outlined,
            iconColor: const Color(0xFFE91E63),
            label: l10n.age,
            child: _inlineField(
              controller: _ageController,
              placeholder: '填写年龄',
              validator: (v) {
                if (v == null || v.isEmpty) return l10n.pleaseEnterAge;
                final a = int.tryParse(v);
                if (a == null || a < 1 || a > 150) return l10n.invalidAge;
                return null;
              },
            ),
            trailing: const Text('岁',
                style: TextStyle(
                    color: _labelText,
                    fontSize: 14,
                    fontWeight: FontWeight.w500)),
          ),
          _inputRow(
            icon: Icons.person_outline,
            iconColor: const Color(0xFF9B6FFF),
            label: l10n.gender,
            onTap: () => _showGenderPicker(l10n),
            child: Text(
              _gender == 'male' ? l10n.male : l10n.female,
              style: const TextStyle(
                  fontSize: 17, fontWeight: FontWeight.bold, color: _darkText),
            ),
            trailing: const Icon(Icons.keyboard_arrow_down_rounded,
                color: _labelText, size: 24),
          ),
          _inputRow(
            icon: Icons.monitor_heart_outlined,
            iconColor: const Color(0xFF34C759),
            label: l10n.activityLevel,
            onTap: () => _showActivityPicker(l10n),
            child: Text(
              _getActivityLabel(l10n),
              style: const TextStyle(
                  fontSize: 17, fontWeight: FontWeight.bold, color: _darkText),
            ),
            trailing: const Icon(Icons.keyboard_arrow_down_rounded,
                color: _labelText, size: 24),
            showDivider: false,
          ),
        ],
      ),
    );
  }

  Widget _inputRow({
    required IconData icon,
    required Color iconColor,
    required String label,
    required Widget child,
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
                child,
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
            ? GestureDetector(
                onTap: onTap,
                behavior: HitTestBehavior.opaque,
                child: content)
            : content,
        if (showDivider)
          Divider(
            color: const Color(0xFFE0E5EE).withValues(alpha: 0.6),
            height: 1,
          ),
      ],
    );
  }

  Widget _inlineField({
    required TextEditingController controller,
    required String placeholder,
    String? Function(String?)? validator,
  }) {
    return TextFormField(
      controller: controller,
      keyboardType: TextInputType.number,
      validator: validator,
      style: const TextStyle(
        fontSize: 17,
        fontWeight: FontWeight.bold,
        color: _darkText,
      ),
      decoration: InputDecoration(
        hintText: placeholder,
        hintStyle: const TextStyle(
            fontSize: 17, fontWeight: FontWeight.normal, color: _labelText),
        border: InputBorder.none,
        isDense: true,
        contentPadding: EdgeInsets.zero,
      ),
    );
  }

  // ────────── CTA button ──────────

  Widget _buildCalculateButton(AppLocalizations l10n) {
    return GestureDetector(
      onTap: _isCalculating ? null : _calculate,
      child: Container(
        height: 58,
        decoration: BoxDecoration(
          gradient: _isCalculating
              ? LinearGradient(
                  colors: [Colors.grey.shade400, Colors.grey.shade500])
              : const LinearGradient(
                  colors: [Color(0xFF5B8EFF), Color(0xFF7C5BFF)],
                  begin: Alignment.centerLeft,
                  end: Alignment.centerRight,
                ),
          borderRadius: BorderRadius.circular(28),
          boxShadow: _isCalculating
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
            if (_isCalculating)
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
              _isCalculating ? l10n.calculating : l10n.calculateCalories,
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

  // ────────── Tip card ──────────

  Widget _buildTipCard() {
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
          Row(
            children: [
              Container(
                width: 22,
                height: 22,
                decoration: const BoxDecoration(
                  color: Color(0xFF5B7FFF),
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 10),
              const Text('小贴士',
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                    color: Color(0xFF5B7FFF),
                  )),
            ],
          ),
          const SizedBox(height: 12),
          const Text(
            'Mifflin-St Jeor 公式被认为是目前计算基础代谢率（BMR）最准确的公式之一。结合您的活动水平，我们将为您提供最科学的能量消耗参考。',
            style: TextStyle(
              fontSize: 14,
              color: _darkText,
              height: 1.6,
            ),
          ),
        ],
      ),
    );
  }

  // ────────── Results ──────────

  Widget _buildResults(AppLocalizations l10n) {
    final bmr = (_result!['bmr'] is int)
        ? _result!['bmr'] as int
        : (_result!['bmr'] as num?)?.toInt();
    final tdee = (_result!['tdee'] is int)
        ? _result!['tdee'] as int
        : (_result!['tdee'] as num?)?.toInt();
    final bmi = (_result!['bmi'] is double)
        ? _result!['bmi'] as double
        : (_result!['bmi'] as num?)?.toDouble();
    final bmiCategory = _result!['bmi_category'] as String?;
    final recommendedCalories =
        _result!['recommended_calories'] as Map<String, dynamic>?;
    final activityDesc = _result!['activity_description'] as String?;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // BMI
        _neumorphicCard(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: Column(
              children: [
                Text(l10n.bmiTitle,
                    style: const TextStyle(
                        fontSize: 14, color: _labelText)),
                const SizedBox(height: 8),
                Text(
                  bmi?.toStringAsFixed(1) ?? '0',
                  style: TextStyle(
                    fontSize: 44,
                    fontWeight: FontWeight.bold,
                    color: _getBMITextColor(bmiCategory),
                  ),
                ),
                Container(
                  padding:
                      const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
                  decoration: BoxDecoration(
                    color: _getBMIColor(bmiCategory),
                    borderRadius: BorderRadius.circular(12),
                  ),
                  child: Text(
                    _getLocalizedBMICategory(bmiCategory),
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                      color: _getBMITextColor(bmiCategory),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        // BMR & TDEE
        _neumorphicCard(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(l10n.dailyEnergyExpenditure,
                    style: const TextStyle(
                        fontSize: 15,
                        fontWeight: FontWeight.bold,
                        color: _darkText)),
                const SizedBox(height: 14),
                _metricRow(l10n.bmr, '$bmr kcal', l10n.bmrDesc,
                    const Color(0xFF5B7FFF)),
                Divider(
                    color: const Color(0xFFE0E5EE).withValues(alpha: 0.6),
                    height: 24),
                _metricRow(l10n.tdee, '$tdee kcal', activityDesc ?? '',
                    const Color(0xFF34C759)),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),

        // Recommended
        if (recommendedCalories != null)
          _neumorphicCard(
            child: Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.recommendedDailyIntake,
                      style: const TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.bold,
                          color: _darkText)),
                  const SizedBox(height: 14),
                  _goalRow(
                    l10n.weightLossGoal,
                    _safeInt(recommendedCalories['weight_loss']),
                    Icons.trending_down,
                    const Color(0xFF34C759),
                  ),
                  Divider(
                      color:
                          const Color(0xFFE0E5EE).withValues(alpha: 0.6),
                      height: 24),
                  _goalRow(
                    l10n.maintainWeight,
                    _safeInt(recommendedCalories['maintenance']),
                    Icons.remove,
                    const Color(0xFF5B7FFF),
                  ),
                  Divider(
                      color:
                          const Color(0xFFE0E5EE).withValues(alpha: 0.6),
                      height: 24),
                  _goalRow(
                    l10n.weightGainGoal,
                    _safeInt(recommendedCalories['weight_gain']),
                    Icons.trending_up,
                    const Color(0xFFFFA726),
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 16),

        // Save
        GestureDetector(
          onTap: _saveToProfile,
          child: Container(
            height: 52,
            decoration: BoxDecoration(
              color: const Color(0xFFEDF1F7),
              borderRadius: BorderRadius.circular(22),
              boxShadow: _neumorphicShadow(intensity: 0.6),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Icon(Icons.save_outlined,
                    size: 20, color: Color(0xFF5B7FFF)),
                const SizedBox(width: 8),
                Text(l10n.saveToHealthProfile,
                    style: const TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                      color: Color(0xFF5B7FFF),
                    )),
              ],
            ),
          ),
        ),
      ],
    );
  }

  int? _safeInt(dynamic v) =>
      v is int ? v : (v is num ? v.toInt() : null);

  Widget _metricRow(
      String label, String value, String desc, Color accent) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label,
            style: const TextStyle(fontSize: 13, color: _labelText)),
        const SizedBox(height: 4),
        Text(value,
            style: TextStyle(
                fontSize: 22, fontWeight: FontWeight.bold, color: accent)),
        if (desc.isNotEmpty) ...[
          const SizedBox(height: 4),
          Text(desc,
              style: const TextStyle(fontSize: 12, color: _labelText)),
        ],
      ],
    );
  }

  Widget _goalRow(String label, int? cal, IconData icon, Color color) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Row(
          children: [
            Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: color.withValues(alpha: 0.12),
                borderRadius: BorderRadius.circular(10),
              ),
              child: Icon(icon, color: color, size: 18),
            ),
            const SizedBox(width: 10),
            Text(label,
                style: const TextStyle(fontSize: 14, color: _darkText)),
          ],
        ),
        Text('$cal kcal/天',
            style: TextStyle(
                fontSize: 16, fontWeight: FontWeight.bold, color: color)),
      ],
    );
  }

  // ────────── Pickers ──────────

  void _showGenderPicker(AppLocalizations l10n) {
    showModalBottomSheet(
      context: context,
      backgroundColor: Colors.transparent,
      builder: (ctx) => Container(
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
                  borderRadius: BorderRadius.circular(2)),
            ),
            const SizedBox(height: 20),
            Text(l10n.gender,
                style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: _darkText)),
            const SizedBox(height: 20),
            _pickerOption(l10n.male, 'male', _gender, (v) {
              setState(() => _gender = v);
              Navigator.pop(ctx);
            }, const Color(0xFF5B7FFF)),
            const SizedBox(height: 10),
            _pickerOption(l10n.female, 'female', _gender, (v) {
              setState(() => _gender = v);
              Navigator.pop(ctx);
            }, const Color(0xFF5B7FFF)),
            const SizedBox(height: 16),
          ],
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
      builder: (ctx) => Container(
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
                  borderRadius: BorderRadius.circular(2)),
            ),
            const SizedBox(height: 20),
            Text(l10n.activityLevel,
                style: const TextStyle(
                    fontSize: 17,
                    fontWeight: FontWeight.bold,
                    color: _darkText)),
            const SizedBox(height: 16),
            ...items.map((item) => Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: _pickerOption(
                      item.$2, item.$1, _activityLevel, (v) {
                    setState(() => _activityLevel = v);
                    Navigator.pop(ctx);
                  }, const Color(0xFF34C759)),
                )),
            const SizedBox(height: 8),
          ],
        ),
      ),
    );
  }

  Widget _pickerOption(String label, String value, String current,
      void Function(String) onSelect, Color accent) {
    final isSelected = current == value;
    return GestureDetector(
      onTap: () => onSelect(value),
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 14),
        decoration: BoxDecoration(
          color: isSelected
              ? accent.withValues(alpha: 0.1)
              : const Color(0xFFEDF1F7),
          borderRadius: BorderRadius.circular(16),
          border: isSelected
              ? Border.all(color: accent.withValues(alpha: 0.4), width: 1.5)
              : null,
        ),
        child: Center(
          child: Text(label,
              style: TextStyle(
                fontSize: 15,
                fontWeight: isSelected ? FontWeight.bold : FontWeight.w500,
                color: isSelected ? accent : _darkText,
              )),
        ),
      ),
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

  String _getLocalizedBMICategory(String? category) {
    final l10n = AppLocalizations.of(context)!;
    switch (category) {
      case 'underweight':
      case '偏瘦':
        return l10n.underweight;
      case 'normal':
      case '正常':
        return l10n.normal;
      case 'overweight':
      case '偏胖':
        return l10n.overweight;
      case 'obese':
      case '肥胖':
        return l10n.obese;
      default:
        return category ?? '';
    }
  }

  Color _getBMIColor(String? category) {
    switch (category) {
      case 'underweight':
      case '偏瘦':
        return const Color(0xFFE8F0FE);
      case 'normal':
      case '正常':
        return const Color(0xFFECF9EF);
      case 'overweight':
      case '偏胖':
        return const Color(0xFFFFF3E0);
      case 'obese':
      case '肥胖':
        return const Color(0xFFFDE8EA);
      default:
        return const Color(0xFFF2F4F8);
    }
  }

  Color _getBMITextColor(String? category) {
    switch (category) {
      case 'underweight':
      case '偏瘦':
        return const Color(0xFF5B7FFF);
      case 'normal':
      case '正常':
        return const Color(0xFF34C759);
      case 'overweight':
      case '偏胖':
        return const Color(0xFFFFA726);
      case 'obese':
      case '肥胖':
        return const Color(0xFFE74C5A);
      default:
        return _darkText;
    }
  }
}
