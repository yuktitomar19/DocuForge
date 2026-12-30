import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'routes/ResumeBuilder/app_router.dart';
import 'screens/ResumeBuilder/dashboard_screen.dart';
import 'theme/ResumeBuilder/app_theme.dart';

final GoRouter _router = GoRouter(
  initialLocation: '/',
  routes: [
    GoRoute(
      path: '/',
      name: 'home',
      builder: (context, state) => const DashboardScreen(),
    ),
    ...resumeBuilderRoutes,
  ],
);

void main() {
  runApp(const ProviderScope(child: DocuForgeApp()));
}

class DocuForgeApp extends StatelessWidget {
  const DocuForgeApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp.router(
      debugShowCheckedModeBanner: false,
      title: 'DocuForge',
      theme: AppTheme.darkTheme,
      routerConfig: _router,
    );
  }
}
