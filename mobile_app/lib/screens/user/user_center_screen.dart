import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:go_router/go_router.dart';
import 'package:cached_network_image/cached_network_image.dart';
import 'package:image_picker/image_picker.dart';

import '../../core/constants/api_constants.dart';
import '../../providers/auth_provider.dart';
import '../../providers/user_provider.dart';
import '../../providers/token_provider.dart';
import '../../l10n/app_localizations.dart';

/// 用户中心页面
class UserCenterScreen extends StatefulWidget {
  const UserCenterScreen({super.key});

  @override
  State<UserCenterScreen> createState() => _UserCenterScreenState();
}

class _UserCenterScreenState extends State<UserCenterScreen> {
  @override
  void initState() {
    super.initState();
    _loadData();
  }
  
  Future<void> _loadData() async {
    final userProvider = context.read<UserProvider>();
    final tokenProvider = context.read<TokenProvider>();
    
    await Future.wait([
      userProvider.loadProfile(),
      tokenProvider.loadBalance(),
      tokenProvider.loadRecords(),
    ]);
  }
  
  @override
  Widget build(BuildContext context) {
    final l10n = AppLocalizations.of(context)!;
    final userProvider = context.watch<UserProvider>();
    final tokenProvider = context.watch<TokenProvider>();
    final authProvider = context.watch<AuthProvider>();
    final profile = userProvider.profile;
    
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.userCenter),
        leading: IconButton(
          icon: const Icon(Icons.arrow_back),
          onPressed: () => context.pop(),
        ),
      ),
      body: RefreshIndicator(
        onRefresh: _loadData,
        child: SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 用户信息卡片
              Container(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      Theme.of(context).primaryColor.withOpacity(0.15),
                      Theme.of(context).primaryColor.withOpacity(0.05),
                    ],
                  ),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: Theme.of(context).primaryColor.withOpacity(0.2),
                    width: 1.5,
                  ),
                ),
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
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
                              Theme.of(context).primaryColor,
                              Theme.of(context).primaryColor.withOpacity(0.8),
                            ],
                          ),
                          boxShadow: [
                            BoxShadow(
                              color: Theme.of(context).primaryColor.withOpacity(0.4),
                              blurRadius: 12,
                              offset: const Offset(0, 4),
                            ),
                          ],
                        ),
                        child: CircleAvatar(
                          radius: 44,
                          backgroundColor: Colors.white,
                          child: _buildAvatarContent(context, profile),
                        ),
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      profile?.nickname ?? profile?.username ?? l10n.user,
                      style: const TextStyle(
                        fontSize: 22,
                        fontWeight: FontWeight.bold,
                      ),
                    ),
                    if (profile?.email != null) ...[
                      const SizedBox(height: 6),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(Icons.email_outlined, size: 16, color: Colors.grey.shade600),
                          const SizedBox(width: 4),
                          Text(
                            profile!.email!,
                            style: TextStyle(color: Colors.grey.shade600, fontSize: 14),
                          ),
                        ],
                      ),
                    ],
                    const SizedBox(height: 20),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        onPressed: () => context.push('/user/edit'),
                        icon: const Icon(Icons.edit_outlined),
                        label: Text(l10n.editProfile),
                        style: ElevatedButton.styleFrom(
                          padding: const EdgeInsets.symmetric(vertical: 12),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              
              // 设置选项
              Card(
                child: Column(
                  children: [
                    ListTile(
                      leading: Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: Colors.blue.withOpacity(0.1),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Icon(Icons.history, color: Colors.blue),
                      ),
                      title: Text(
                        l10n.travelHistory,
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                      subtitle: Text(l10n.travelHistoryDesc),
                      trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                      onTap: () => context.push('/travel/history'),
                    ),
                    const Divider(height: 1),
                    ListTile(
                      leading: Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: Colors.red.withOpacity(0.1),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Icon(Icons.favorite, color: Colors.red),
                      ),
                      title: Text(
                        l10n.healthProfile,
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                      subtitle: Text(l10n.healthProfileDesc),
                      trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                      onTap: () => context.push('/user/health'),
                    ),
                    const Divider(height: 1),
                    ListTile(
                      leading: Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: Colors.green.withOpacity(0.1),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Icon(Icons.calculate, color: Colors.green),
                      ),
                      title: Text(
                        l10n.calorieCalculator,
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                      subtitle: Text(l10n.calorieCalculatorDesc),
                      trailing: const Icon(Icons.arrow_forward_ios, size: 16),
                      onTap: () => context.push('/dining/calculator'),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              
              // Token 余额卡片
              Container(
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      Colors.amber.withOpacity(0.2),
                      Colors.amber.withOpacity(0.1),
                    ],
                  ),
                  borderRadius: BorderRadius.circular(20),
                  border: Border.all(
                    color: Colors.amber.withOpacity(0.3),
                    width: 1.5,
                  ),
                ),
                padding: const EdgeInsets.all(24),
                child: Column(
                  children: [
                    Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          padding: const EdgeInsets.all(8),
                          decoration: BoxDecoration(
                            color: Colors.amber,
                            shape: BoxShape.circle,
                            boxShadow: [
                              BoxShadow(
                                color: Colors.amber.withOpacity(0.4),
                                blurRadius: 8,
                                offset: const Offset(0, 2),
                              ),
                            ],
                          ),
                          child: const Icon(
                            Icons.bolt,
                            size: 32,
                            color: Colors.white,
                          ),
                        ),
                        const SizedBox(width: 16),
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              '${tokenProvider.balance}',
                              style: const TextStyle(
                              fontSize: 40,
                              fontWeight: FontWeight.bold,
                              color: Colors.amber,
                            ),
                          ),
                          Text(
                            l10n.tokenBalanceLabel,
                            style: const TextStyle(
                              fontSize: 14,
                              color: Colors.grey,
                            ),
                          ),
                          ],
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton.icon(
                        onPressed: _handleSignin,
                        icon: const Icon(Icons.calendar_today),
                        label: Text(l10n.dailySigninReward),
                        style: ElevatedButton.styleFrom(
                          backgroundColor: Colors.amber,
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 14),
                        ),
                      ),
                    ),
                    if (profile?.signinStreak != null && profile!.signinStreak > 0) ...[
                      const SizedBox(height: 12),
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                        decoration: BoxDecoration(
                          color: Colors.green.withOpacity(0.15),
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.local_fire_department, size: 16, color: Colors.orange),
                            const SizedBox(width: 4),
                            Text(
                              l10n.consecutiveSignin(profile.signinStreak),
                              style: const TextStyle(
                                color: Colors.orange,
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
              ),
              const SizedBox(height: 16),
              
              // Token 记录
              Text(
                l10n.tokenRecords,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.bold,
                ),
              ),
              const SizedBox(height: 8),
              if (tokenProvider.isLoading)
                const Center(child: CircularProgressIndicator())
              else if (tokenProvider.records.isEmpty)
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(32),
                    child: Center(
                      child: Text(
                        l10n.noRecords,
                        style: TextStyle(color: Colors.grey.shade600),
                      ),
                    ),
                  ),
                )
              else
                ...tokenProvider.records.map((record) => Card(
                      margin: const EdgeInsets.only(bottom: 8),
                      child: ListTile(
                        leading: CircleAvatar(
                          backgroundColor: record.isIncome
                              ? Colors.green.withOpacity(0.1)
                              : Colors.red.withOpacity(0.1),
                          child: Icon(
                            record.isIncome ? Icons.add : Icons.remove,
                            color: record.isIncome ? Colors.green : Colors.red,
                          ),
                        ),
                        title: Text(_getTokenTypeDisplay(l10n, record.transactionType)),
                        subtitle: record.description != null
                            ? Text(record.description!)
                            : null,
                        trailing: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          crossAxisAlignment: CrossAxisAlignment.end,
                          children: [
                            Text(
                              '${record.amount > 0 ? '+' : ''}${record.amount}',
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                                color: record.isIncome ? Colors.green : Colors.red,
                              ),
                            ),
                            Text(
                              AppLocalizations.of(context)!.balance(record.balanceAfter),
                              style: TextStyle(
                                fontSize: 12,
                                color: Colors.grey.shade600,
                              ),
                            ),
                          ],
                        ),
                      ),
                    )),
              const SizedBox(height: 24),
              
              // 登出按钮
              OutlinedButton.icon(
                onPressed: () async {
                  await authProvider.logout();
                  if (context.mounted) {
                    context.go('/login');
                  }
                },
                icon: const Icon(Icons.logout, color: Colors.red),
                label: Text(l10n.signout, style: const TextStyle(color: Colors.red)),
                style: OutlinedButton.styleFrom(
                  padding: const EdgeInsets.all(16),
                  side: const BorderSide(color: Colors.red),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
  
  Widget _buildAvatarContent(BuildContext context, dynamic profile) {
    final url = profile?.avatarUrl as String?;
    final hasUrl = url != null && url.isNotEmpty;
    return CircleAvatar(
      radius: 44,
      backgroundColor: hasUrl ? Colors.grey.shade200 : Colors.transparent,
      backgroundImage: hasUrl
          ? CachedNetworkImageProvider(ApiConstants.staticBaseUrl + url!)
          : null,
      child: hasUrl
          ? null
          : Text(
              profile?.nickname?.substring(0, 1).toUpperCase() ??
                  profile?.username.substring(0, 1).toUpperCase() ??
                  'U',
              style: const TextStyle(
                fontSize: 36,
                fontWeight: FontWeight.bold,
                color: Colors.white,
              ),
            ),
    );
  }

  void _showAvatarOptions(
    BuildContext context,
    UserProvider userProvider,
    AppLocalizations l10n,
  ) {
    final url = userProvider.profile?.avatarUrl as String?;
    final hasAvatar = url != null && url.isNotEmpty;
    showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.camera_alt),
              title: Text(l10n.takePhoto),
              onTap: () async {
                await _pickAndUpload(context, ctx, userProvider, l10n, ImageSource.camera);
              },
            ),
            ListTile(
              leading: const Icon(Icons.photo_library),
              title: Text(l10n.chooseFromGallery),
              onTap: () async {
                await _pickAndUpload(context, ctx, userProvider, l10n, ImageSource.gallery);
              },
            ),
            if (hasAvatar)
              ListTile(
                leading: Icon(Icons.delete_outline, color: Colors.red.shade700),
                title: Text(l10n.removeAvatar, style: TextStyle(color: Colors.red.shade700)),
                onTap: () async {
                  await _removeAvatar(context, ctx, userProvider, l10n);
                },
              ),
            ListTile(
              leading: const Icon(Icons.close),
              title: Text(l10n.cancel),
              onTap: () => Navigator.pop(ctx),
            ),
          ],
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
    final x = await picker.pickImage(source: source, maxWidth: 800, imageQuality: 85);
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
        backgroundColor: ok ? Colors.green : Colors.red,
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
              l10n.signinSuccess(result['tokens_gained'], result['streak']),
            ),
          ),
        );
        _loadData();
      } else {
        // 显示具体的错误消息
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

