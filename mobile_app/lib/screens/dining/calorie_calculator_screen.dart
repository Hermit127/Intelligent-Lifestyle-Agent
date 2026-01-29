import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../services/api_service.dart';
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
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('计算失败: $e')),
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
        
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('已保存到健康档案')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('保存失败: $e')),
        );
      }
    }
  }
  
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('卡路里计算器'),
        actions: [
          if (_result != null)
            IconButton(
              icon: const Icon(Icons.save),
              onPressed: _saveToProfile,
              tooltip: '保存到健康档案',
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
                color: Colors.blue.shade50,
                child: const Padding(
                  padding: EdgeInsets.all(16),
                  child: Column(
                    children: [
                      Icon(Icons.calculate, size: 48, color: Colors.blue),
                      SizedBox(height: 8),
                      Text(
                        '计算您的每日卡路里需求',
                        style: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      SizedBox(height: 4),
                      Text(
                        '基于科学的Mifflin-St Jeor公式',
                        style: TextStyle(fontSize: 12, color: Colors.grey),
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
                decoration: const InputDecoration(
                  labelText: '身高（厘米）',
                  prefixIcon: Icon(Icons.height),
                  border: OutlineInputBorder(),
                  hintText: '例如：175',
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return '请输入身高';
                  }
                  final height = int.tryParse(value);
                  if (height == null || height < 50 || height > 300) {
                    return '请输入有效的身高（50-300厘米）';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              
              // 体重输入
              TextFormField(
                controller: _weightController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: '体重（公斤）',
                  prefixIcon: Icon(Icons.monitor_weight),
                  border: OutlineInputBorder(),
                  hintText: '例如：70',
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return '请输入体重';
                  }
                  final weight = int.tryParse(value);
                  if (weight == null || weight < 20 || weight > 500) {
                    return '请输入有效的体重（20-500公斤）';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              
              // 年龄输入
              TextFormField(
                controller: _ageController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: '年龄',
                  prefixIcon: Icon(Icons.cake),
                  border: OutlineInputBorder(),
                  hintText: '例如：30',
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return '请输入年龄';
                  }
                  final age = int.tryParse(value);
                  if (age == null || age < 1 || age > 150) {
                    return '请输入有效的年龄（1-150岁）';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 16),
              
              // 性别选择
              DropdownButtonFormField<String>(
                value: _gender,
                decoration: const InputDecoration(
                  labelText: '性别',
                  prefixIcon: Icon(Icons.person),
                  border: OutlineInputBorder(),
                ),
                items: const [
                  DropdownMenuItem(value: 'male', child: Text('男')),
                  DropdownMenuItem(value: 'female', child: Text('女')),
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
                decoration: const InputDecoration(
                  labelText: '活动水平',
                  prefixIcon: Icon(Icons.directions_run),
                  border: OutlineInputBorder(),
                ),
                items: const [
                  DropdownMenuItem(
                    value: 'sedentary',
                    child: Text('久坐（很少运动）'),
                  ),
                  DropdownMenuItem(
                    value: 'light',
                    child: Text('轻度活动（每周1-3天）'),
                  ),
                  DropdownMenuItem(
                    value: 'moderate',
                    child: Text('中度活动（每周3-5天）'),
                  ),
                  DropdownMenuItem(
                    value: 'active',
                    child: Text('高度活动（每周6-7天）'),
                  ),
                  DropdownMenuItem(
                    value: 'very_active',
                    child: Text('非常活跃（每天运动）'),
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
                    _isCalculating ? '计算中...' : '计算卡路里',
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
                const Text(
                  'BMI 身体质量指数',
                  style: TextStyle(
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
                  bmiCategory ?? '',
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
                const Text(
                  '每日能量消耗',
                  style: TextStyle(
                    fontSize: 16,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 16),
                _buildMetricRow('基础代谢率 (BMR)', '$bmr kcal', '静息状态下的能量消耗'),
                const Divider(height: 24),
                _buildMetricRow('总日消耗 (TDEE)', '$tdee kcal', activityDesc ?? ''),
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
                  const Text(
                    '推荐每日摄入',
                    style: TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                  const SizedBox(height: 16),
                  _buildCalorieGoalRow(
                    '减重目标',
                    (recommendedCalories['weight_loss'] is int)
                        ? recommendedCalories['weight_loss'] as int
                        : (recommendedCalories['weight_loss'] as num?)?.toInt(),
                    Icons.trending_down,
                    Colors.green,
                  ),
                  const Divider(height: 24),
                  _buildCalorieGoalRow(
                    '维持体重',
                    (recommendedCalories['maintenance'] is int)
                        ? recommendedCalories['maintenance'] as int
                        : (recommendedCalories['maintenance'] as num?)?.toInt(),
                    Icons.remove,
                    Colors.blue,
                  ),
                  const Divider(height: 24),
                  _buildCalorieGoalRow(
                    '增重目标',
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
          label: const Text('保存到健康档案'),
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
  
  Color _getBMIColor(String? category) {
    switch (category) {
      case '偏瘦':
        return Colors.blue.shade50;
      case '正常':
        return Colors.green.shade50;
      case '偏胖':
        return Colors.orange.shade50;
      case '肥胖':
        return Colors.red.shade50;
      default:
        return Colors.grey.shade50;
    }
  }
}
