import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';

import '../../providers/user_provider.dart';

/// 编辑档案页面
class ProfileEditScreen extends StatefulWidget {
  const ProfileEditScreen({super.key});

  @override
  State<ProfileEditScreen> createState() => _ProfileEditScreenState();
}

class _ProfileEditScreenState extends State<ProfileEditScreen> {
  final _formKey = GlobalKey<FormState>();
  late TextEditingController _nicknameController;
  
  final List<String> _availableAllergies = [
    '海鲜',
    '花生',
    '麸质',
    '蛋类',
    '奶制品',
    '坚果',
    '大豆',
  ];
  
  final List<String> _availablePreferences = [
    '素食',
    '低糖',
    '低脂',
    '低盐',
    '高蛋白',
    '无辣',
  ];
  
  Set<String> _selectedAllergies = {};
  Set<String> _selectedPreferences = {};
  
  @override
  void initState() {
    super.initState();
    final profile = context.read<UserProvider>().profile;
    _nicknameController = TextEditingController(text: profile?.nickname ?? '');
    _selectedAllergies = Set.from(profile?.allergies ?? []);
    _selectedPreferences = Set.from(profile?.dietaryPreferences ?? []);
  }
  
  @override
  void dispose() {
    _nicknameController.dispose();
    super.dispose();
  }
  
  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) return;
    
    final userProvider = context.read<UserProvider>();
    final success = await userProvider.updateProfile(
      nickname: _nicknameController.text.trim().isNotEmpty 
          ? _nicknameController.text.trim() 
          : null,
      allergies: _selectedAllergies.toList(),
      dietaryPreferences: _selectedPreferences.toList(),
    );
    
    if (mounted) {
      if (success) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('保存成功')),
        );
        context.pop();
      } else {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('保存失败，请稍后重试')),
        );
      }
    }
  }
  
  @override
  Widget build(BuildContext context) {
    final userProvider = context.watch<UserProvider>();
    
    return Scaffold(
      appBar: AppBar(
        title: const Text('编辑档案'),
        actions: [
          TextButton(
            onPressed: userProvider.isLoading ? null : _saveProfile,
            child: const Text('保存'),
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
              // 基础信息
              Row(
                children: [
                  Icon(Icons.info_outline, color: Theme.of(context).primaryColor, size: 24),
                  const SizedBox(width: 8),
                  const Text(
                    '基础信息',
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 16),
              Card(
                elevation: 2,
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: TextFormField(
                    controller: _nicknameController,
                    decoration: const InputDecoration(
                      labelText: '昵称',
                      hintText: '给自己起个好听的昵称吧',
                      prefixIcon: Icon(Icons.person_outline),
                      border: InputBorder.none,
                      filled: false,
                    ),
                    validator: (value) {
                      if (value != null && value.length > 20) {
                        return '昵称最多20个字符';
                      }
                      return null;
                    },
                  ),
                ),
              ),
              const SizedBox(height: 32),
              
              // 过敏源
              Row(
                children: [
                  Icon(Icons.warning_amber_outlined, color: Colors.red[700], size: 24),
                  const SizedBox(width: 8),
                  const Text(
                    '过敏源',
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                '选择您的过敏源，AI 将在菜单识别时自动提醒',
                style: TextStyle(
                  color: Colors.grey[600],
                  fontSize: 14,
                ),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.red[50],
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: Colors.red[200]!,
                    width: 1.5,
                  ),
                ),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _availableAllergies.map((allergy) {
                    final isSelected = _selectedAllergies.contains(allergy);
                    return FilterChip(
                      label: Text(allergy),
                      selected: isSelected,
                      selectedColor: Colors.red[300],
                      checkmarkColor: Colors.white,
                      backgroundColor: Colors.white,
                      side: BorderSide(
                        color: isSelected ? Colors.red[300]! : Colors.red[200]!,
                        width: 1.5,
                      ),
                      onSelected: (selected) {
                        setState(() {
                          if (selected) {
                            _selectedAllergies.add(allergy);
                          } else {
                            _selectedAllergies.remove(allergy);
                          }
                        });
                      },
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 32),
              
              // 饮食偏好
              Row(
                children: [
                  Icon(Icons.restaurant_outlined, color: Colors.green[700], size: 24),
                  const SizedBox(width: 8),
                  const Text(
                    '饮食偏好',
                    style: TextStyle(
                      fontSize: 20,
                      fontWeight: FontWeight.bold,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                '选择您的饮食偏好，获得更精准的推荐',
                style: TextStyle(
                  color: Colors.grey[600],
                  fontSize: 14,
                ),
              ),
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(16),
                decoration: BoxDecoration(
                  color: Colors.green[50],
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: Colors.green[200]!,
                    width: 1.5,
                  ),
                ),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: _availablePreferences.map((pref) {
                    final isSelected = _selectedPreferences.contains(pref);
                    return FilterChip(
                      label: Text(pref),
                      selected: isSelected,
                      selectedColor: Colors.green[300],
                      checkmarkColor: Colors.white,
                      backgroundColor: Colors.white,
                      side: BorderSide(
                        color: isSelected ? Colors.green[300]! : Colors.green[200]!,
                        width: 1.5,
                      ),
                      onSelected: (selected) {
                        setState(() {
                          if (selected) {
                            _selectedPreferences.add(pref);
                          } else {
                            _selectedPreferences.remove(pref);
                          }
                        });
                      },
                    );
                  }).toList(),
                ),
              ),
              const SizedBox(height: 32),
              
              // 保存按钮
              SizedBox(
                width: double.infinity,
                height: 54,
                child: ElevatedButton.icon(
                  onPressed: userProvider.isLoading ? null : _saveProfile,
                  icon: userProvider.isLoading
                      ? const SizedBox(
                          height: 24,
                          width: 24,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            valueColor: AlwaysStoppedAnimation<Color>(Colors.white),
                          ),
                        )
                      : const Icon(Icons.check_circle_outline),
                  label: Text(
                    userProvider.isLoading ? '保存中...' : '保存设置',
                    style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
                  ),
                  style: ElevatedButton.styleFrom(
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

