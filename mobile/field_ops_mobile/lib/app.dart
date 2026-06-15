// Composition root: build the dependency graph once and expose it via providers.
//
// Order matters — leaf deps first (TokenStore, DB), then things that depend on
// them (ApiClient, repositories), then blocs. flutter_bloc's RepositoryProvider /
// BlocProvider make these available to any descendant via context.read<T>().
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import 'bloc/auth_bloc.dart';
import 'bloc/task_bloc.dart';
import 'data/api_client.dart';
import 'data/auth_repository.dart';
import 'data/local/database.dart';
import 'data/location_repository.dart';
import 'data/task_repository.dart';
import 'data/token_store.dart';
import 'screens/login_screen.dart';
import 'screens/tasks_screen.dart';
import 'services/location_service.dart';

class FieldOpsApp extends StatelessWidget {
  const FieldOpsApp({super.key});

  @override
  Widget build(BuildContext context) {
    // Build the singletons that live for the whole app session.
    final tokens = TokenStore();
    final api = ApiClient(tokens);
    final db = AppDatabase();
    final locationRepo = LocationRepository(api, db);

    return MultiRepositoryProvider(
      providers: [
        RepositoryProvider.value(value: AuthRepository(tokens)),
        RepositoryProvider.value(value: TaskRepository(api)),
        RepositoryProvider.value(value: locationRepo),
        RepositoryProvider.value(value: LocationService(locationRepo)),
      ],
      child: MultiBlocProvider(
        providers: [
          BlocProvider(
            create: (ctx) =>
                AuthBloc(ctx.read<AuthRepository>())..add(AuthCheckRequested()),
          ),
          BlocProvider(create: (ctx) => TaskBloc(ctx.read<TaskRepository>())),
        ],
        child: MaterialApp(
          title: 'Field Ops',
          theme: ThemeData(colorSchemeSeed: Colors.indigo, useMaterial3: true),
          // Route purely off auth state — no manual Navigator juggling.
          home: BlocBuilder<AuthBloc, AuthState>(
            builder: (context, state) {
              switch (state.status) {
                case AuthStatus.authenticated:
                  return const TasksScreen();
                case AuthStatus.unauthenticated:
                case AuthStatus.loading:
                  return const LoginScreen();
                case AuthStatus.unknown:
                  return const Scaffold(
                    body: Center(child: CircularProgressIndicator()),
                  );
              }
            },
          ),
        ),
      ),
    );
  }
}
