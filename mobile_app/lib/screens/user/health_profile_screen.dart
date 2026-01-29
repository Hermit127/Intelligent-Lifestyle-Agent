import 'package:flutter/material.dart';
import '../../services/api_service.dart';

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
  
  String _gender = 'male';
  String _activityLevel = 'moderate';
  DateTime? _birthDate;
  
  bool _isLoading = true;
  bool _isSaving = false;
  
  Map<String, dynamic>? _profileData;
  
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
    super.dispose();
  }
  
  Future<void> _loadProfile() async {
    setState(() {
      _isLoading = true;
    });
    
    try {
      final apiService = ApiService();
      final profile = await apiService.getHealthProfile();
      
      if (profile != null && mounted) {
        setState(() {
          _profileData = profile;
          
          if (profile['height_cm'] != null) {
            _heightController.text = profile['height_cm'].toString();
          }
          if (profile['weight_kg'] != null) {
            _weightController.text = profile['weight_kg'].toString();
          }
          if (profile['target_calories'] != null) {
            _targetCaloriesController.text = profile['target_calories'].toString();
          }
          if (profile['gender'] != null) {
            _gender = profile['gender'];
          }
          if (profile['activity_level'] != null) {
            _activityLevel = profile['activity_level'];
          }
          if (profile['birth_date'] != null) {
            try {
              _birthDate = DateTime.parse(profile['birth_date']);
            } catch (e) {
              _birthDate = null;
            }
          }
        });
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('加载失败: $e')),
        );
      }
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }
  
  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) {
      return;
    }
    
    setState(() {
      _isSaving = true;
    });
    
    try {
      final apiService = ApiService();
      
      final result = await apiService.updateHealthProfile(
        heightCm: int.tryParse(_heightController.text),
        weightKg: int.tryParse(_weightController.text),
        gender: _gender,
        birthDate: _birthDate?.toIso8601String().split('T')[0],
        activityLevel: _activityLevel,
        targetCalories: int.tryParse(_targetCaloriesController.text),
      );
      
      if (result != null && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('保存成功')),
        );
        
        // 重新加载数据
        await _loadProfile();
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('保存失败: $e')),
        );
      }
    } finally {
      setState(() {
        _isSaving = false;
      });
    }
  }
  
  Future<void> _selectBirthDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _birthDate ?? DateTime(1990, 1, 1),
      firstDate: DateTime(1900),
      lastDate: DateTime.now(),
    );
    
    if (picked != null) {
      setState(() {
        _birthDate = picked;
      });
    }
  }
  
  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return Scaffold(
        appBar: AppBar(title: const Text('健康档案')),
        body: const Center(child: CircularProgressIndicator()),
      );
    }
    
    return Scaffold(
      appBar: AppBar(
        title: const Text('健康档案'),
        actions: [
          IconButton(
            icon: const Icon(Icons.save),
            onPressed: _isSaving ? null : _saveProfile,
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
              // 当前健康指标展示
              if (_profileData != null && _profileData!['bmr'] != null) ...[
                Card(
                  color: Colors.blue.shade50,
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      children: [
                        const Icon(Icons.favorite, size: 48, color: Colors.red),
                        const SizedBox(height: 8),
                        Text(
                          'BMI: ${_profileData!['bmi']?.toStringAsFixed(1) ?? 'N/A'}',
                          style: const TextStyle(
                            fontSize: 24,
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        Text(
                          '基础代谢: ${_profileData!['bmr']} kcal/天',
                          style: TextStyle(color: Colors.grey.shade700),
                        ),
                        Text(
                          '总日消耗: ${_profileData!['tdee']} kcal/天',
                          style: TextStyle(color: Colors.grey.shade700),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 24),
              ],
              
              // 基本信息
              const Text(
                '基本信息',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              
              TextFormField(
                controller: _heightController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: '身高（厘米）',
                  prefixIcon: Icon(Icons.height),
                  border: OutlineInputBorder(),
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) return null;
                  final height = int.tryParse(value);
                  if (height == null || height < 50 || height > 300) {
                    return '请输入有效的身高（50-300厘米）';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              
              TextFormField(
                controller: _weightController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: '体重（公斤）',
                  prefixIcon: Icon(Icons.monitor_weight),
                  border: OutlineInputBorder(),
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) return null;
                  final weight = int.tryParse(value);
                  if (weight == null || weight < 20 || weight > 500) {
                    return '请输入有效的体重（20-500公斤）';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 12),
              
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
              const SizedBox(height: 12),
              
              InkWell(
                onTap: _selectBirthDate,
                child: InputDecorator(
                  decoration: const InputDecoration(
                    labelText: '出生日期',
                    prefixIcon: Icon(Icons.cake),
                    border: OutlineInputBorder(),
                  ),
                  child: Text(
                    _birthDate != null
                        ? '${_birthDate!.year}-${_birthDate!.month.toString().padLeft(2, '0')}-${_birthDate!.day.toString().padLeft(2, '0')}'
                        : '请选择',
                  ),
                ),
              ),
              const SizedBox(height: 24),
              
              // 活动水平
              const Text(
                '活动水平',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              
              DropdownButtonFormField<String>(
                value: _activityLevel,
                decoration: const InputDecoration(
                  labelText: '日常活动强度',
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
              
              // 目标设置
              const Text(
                '目标设置（选填）',
                style: TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 12),
              
              TextFormField(
                controller: _targetCaloriesController,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: '目标每日卡路里',
                  prefixIcon: Icon(Icons.track_changes),
                  border: OutlineInputBorder(),
                  helperText: '如不填写，系统将根据您的活动水平自动计算',
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) return null;
                  final calories = int.tryParse(value);
                  if (calories == null || calories < 800 || calories > 5000) {
                    return '请输入有效的卡路里（800-5000）';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 24),
              
              // 保存按钮
              SizedBox(
                height: 56,
                child: ElevatedButton.icon(
                  onPressed: _isSaving ? null : _saveProfile,
                  icon: _isSaving
                      ? const SizedBox(
                          height: 24,
                          width: 24,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                          ),
                        )
                      : const Icon(Icons.save),
                  label: Text(
                    _isSaving ? '保存中...' : '保存健康档案',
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
            ],
          ),
        ),
      ),
    );
  }
}
