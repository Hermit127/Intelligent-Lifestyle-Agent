import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../l10n/app_localizations.dart';
import '../../services/api_service.dart';
import '../../providers/ui_settings_provider.dart';
import '../../providers/user_provider.dart';

/// 卡路里计算器页面
class CalorieCalculatorScreen extends StatefulWidget {
  const CalorieCalculatorScreen({super.key});

  @override
  State<CalorieCalculatorScreen> createState() => _CalorieCalculatorScreenState();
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
    if (!_formKey.currentState!.validate()) {
      return;
    }
    
    setState(() {
      _isCalculating = true;
    });
    
    try {
      final apiService = ApiService();
      final result = await apiService.calculateCalories(
        heightCm: int.parse(_heightController.text),
        weightKg: int.parse(_weightController.text),
        gender: _gender,
        age: int.parse(_ageController.text),
        activityLevel: _activityLevel,
      );
      
      if (result != null) {
        setState(() {
          _result = result;
        });
      }
    } catch (e) {
      if (mounted) {
        final l10n = AppLocalizations.of(context)!;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(l10n.calculationFailed(e.toString()))),
        );
      }
    } finally {
      setState(() {
        _isCalculating = false;
      });
    }
  }
  
  Future<void> _saveToProfile() async {
    if (!_formKey.currentState!.validate()) {
      return;
    }
    
    try {
      final apiService = ApiService();
      final birthYear = DateTime.now().year - int.parse(_ageController.text);
      
      await apiService.updateHealthProfile(
        heightCm: int.parse(_heightController.text),
        weightKg: int.parse(_weightController.text),
        gender: _gender,
        birthDate: '$birthYear-01-01',  // 简化为使用年初日期
        activityLevel: _activityLevel,
      );
      
      if (mounted) {
        // 刷新用户信息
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
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final cardOpacity = context.watch<UiSettingsProvider>().cardOpacity;
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.calorieCalculator),
        actions: [
          if (_result != null)
            IconButton(
              icon: const Icon(Icons.save),
              onPressed: _saveToProfile,
              tooltip: l10n.saveToHealthProfile,
            ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 说明卡片
              Card(
                color: const Color(0xFFE7F3FB).withValues(alpha: cardOpacity),
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    children: [
                      const Icon(Icons.calculate, size: 48, color: Colors.blue),
                      const SizedBox(height: 8),
                      Text(
                        l10n.calorieCalculatorTitle,
                        style: const TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        l10n.bmrFormula,
                        style: const TextStyle(fontSize: 12, color: Colors.grey),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 24),
              
              // 身高输入
              TextFormField(
                controller: _heightController,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.heightCm,
                  prefixIcon: const Icon(Icons.height),
                  border: const OutlineInputBorder(),
                  hintText: l10n.heightHint,
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return l10n.pleaseEnterHeight;
                  }
                  final height = int.tryParse(value);
                  if (height == null || height < 50 || height > 300) {
                    return l10n.invalidHeight;
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              
              // 体重输入
              TextFormField(
                controller: _weightController,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.weightKg,
                  prefixIcon: const Icon(Icons.monitor_weight),
                  border: const OutlineInputBorder(),
                  hintText: l10n.weightHint,
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return l10n.pleaseEnterWeight;
                  }
                  final weight = int.tryParse(value);
                  if (weight == null || weight < 20 || weight > 500) {
                    return l10n.invalidWeight;
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              
              // 年龄输入
              TextFormField(
                controller: _ageController,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(
                  labelText: l10n.age,
                  prefixIcon: const Icon(Icons.cake),
                  border: const OutlineInputBorder(),
                  hintText: l10n.ageHint,
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return l10n.pleaseEnterAge;
                  }
                  final age = int.tryParse(value);
                  if (age == null || age < 1 || age > 150) {
                    return l10n.invalidAge;
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              
              // 性别选择
              DropdownButtonFormField<String>(
                value: _gender,
                decoration: InputDecoration(
                  labelText: l10n.gender,
                  labelStyle: const TextStyle(fontWeight: FontWeight.bold),
                  prefixIcon: const Icon(Icons.person),
                  border: const OutlineInputBorder(),
                ),
                items: [
                  DropdownMenuItem(value: 'male', child: Text(l10n.male)),
                  DropdownMenuItem(value: 'female', child: Text(l10n.female)),
                ],
                onChanged: (value) {
                  setState(() {
                    _gender = value!;
                  });
                },
              ),
              const SizedBox(height: 16),
              
              // 活动水平选择
              DropdownButtonFormField<String>(
                value: _activityLevel,
                decoration: InputDecoration(
                  labelText: l10n.activityLevel,
                  labelStyle: const TextStyle(fontWeight: FontWeight.bold),
                  prefixIcon: const Icon(Icons.directions_run),
                  border: const OutlineInputBorder(),
                ),
                items: [
                  DropdownMenuItem(
                    value: 'sedentary',
                    child: Text(l10n.activitySedentary, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'light',
                    child: Text(l10n.activityLight, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'moderate',
                    child: Text(l10n.activityModerate, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'active',
                    child: Text(l10n.activityActive, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                  DropdownMenuItem(
                    value: 'very_active',
                    child: Text(l10n.activityVeryActive, style: const TextStyle(fontWeight: FontWeight.bold)),
                  ),
                ],
                onChanged: (value) {
                  setState(() {
                    _activityLevel = value!;
                  });
                },
              ),
              const SizedBox(height: 24),
              
              // 计算按钮
              SizedBox(
                height: 56,
                child: ElevatedButton.icon(
                  onPressed: _isCalculating ? null : _calculate,
                  icon: _isCalculating
                      ? const SizedBox(
                          height: 24,
                          width: 24,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                          ),
                        )
                      : const Icon(Icons.calculate),
                  label: Text(
                    _isCalculating ? l10n.calculating : l10n.calculateCalories,
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Colors.blue,
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(12),
                    ),
                  ),
                ),
              ),
              
              // 显示结果
              if (_result != null) ...[
                const SizedBox(height: 24),
                _buildResults(),
              ],
            ],
          ),
        ),
      ),
    );
  }
  
  Widget _buildResults() {
    final l10n = AppLocalizations.of(context)!;
    // 安全地转换数值类型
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
    final recommendedCalories = _result!['recommended_calories'] as Map<String, dynamic>?;
    final activityDesc = _result!['activity_description'] as String?;
    
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // BMI卡片
        Card(
          color: _getBMIColor(bmiCategory),
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              children: [
                Text(
                  l10n.bmiTitle,
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 8),
                Text(
                  bmi?.toStringAsFixed(1) ?? '0',
                  style: const TextStyle(
                    fontSize: 48,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                Text(
                  _getLocalizedBMICategory(bmiCategory),
                  style: const TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        
        // 代谢率卡片
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  l10n.dailyEnergyExpenditure,
                  style: const TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 16),
                _buildMetricRow(l10n.bmr, '$bmr kcal', l10n.bmrDesc),
                const Divider(height: 24),
                _buildMetricRow(l10n.tdee, '$tdee kcal', activityDesc ?? ''),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        
        // 推荐卡路里卡片
        if (recommendedCalories != null)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l10n.recommendedDailyIntake,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 16),
                  _buildCalorieGoalRow(
                    l10n.weightLossGoal,
                    (recommendedCalories['weight_loss'] is int)
                        ? recommendedCalories['weight_loss'] as int
                        : (recommendedCalories['weight_loss'] as num?)?.toInt(),
                    Icons.trending_down,
                    Colors.green,
                  ),
                  const Divider(height: 24),
                  _buildCalorieGoalRow(
                    l10n.maintainWeight,
                    (recommendedCalories['maintenance'] is int)
                        ? recommendedCalories['maintenance'] as int
                        : (recommendedCalories['maintenance'] as num?)?.toInt(),
                    Icons.remove,
                    Colors.blue,
                  ),
                  const Divider(height: 24),
                  _buildCalorieGoalRow(
                    l10n.weightGainGoal,
                    (recommendedCalories['weight_gain'] is int)
                        ? recommendedCalories['weight_gain'] as int
                        : (recommendedCalories['weight_gain'] as num?)?.toInt(),
                    Icons.trending_up,
                    Colors.orange,
                  ),
                ],
              ),
            ),
          ),
        const SizedBox(height: 24),
        
        // 保存按钮
        OutlinedButton.icon(
          onPressed: _saveToProfile,
          icon: const Icon(Icons.save),
          label: Text(l10n.saveToHealthProfile),
          style: OutlinedButton.styleFrom(
            minimumSize: const Size(double.infinity, 48),
          ),
        ),
      ],
    );
  }
  
  Widget _buildMetricRow(String label, String value, String description) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: TextStyle(
            fontSize: 14,
            color: Colors.grey.shade600,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          value,
          style: const TextStyle(
            fontSize: 24,
            fontWeight: FontWeight.bold,
          ),
        ),
        if (description.isNotEmpty) ...[
          const SizedBox(height: 4),
          Text(
            description,
            style: TextStyle(
              fontSize: 12,
              color: Colors.grey.shade500,
            ),
          ),
        ],
      ],
    );
  }
  
  Widget _buildCalorieGoalRow(String label, int? calories, IconData icon, Color color) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Row(
          children: [
            Icon(icon, color: color, size: 20),
            const SizedBox(width: 8),
            Text(
              label,
              style: const TextStyle(fontSize: 15),
            ),
          ],
        ),
        Text(
          '$calories kcal/天',
          style: TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.bold,
            color: color,
          ),
        ),
      ],
    );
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
        return Colors.blue.shade50;
      case 'normal':
      case '正常':
        return Colors.green.shade50;
      case 'overweight':
      case '偏胖':
        return Colors.orange.shade50;
      case 'obese':
      case '肥胖':
        return Colors.red.shade50;
      default:
        return Colors.grey.shade50;
    }
  }
}
