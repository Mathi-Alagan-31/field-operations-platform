import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../bloc/auth_bloc.dart';
import '../bloc/task_bloc.dart';
import '../data/location_repository.dart';
import '../services/location_service.dart';

class TasksScreen extends StatefulWidget {
  const TasksScreen({super.key});
  @override
  State<TasksScreen> createState() => _TasksScreenState();
}

class _TasksScreenState extends State<TasksScreen> {
  late final LocationService _locationService;
  Timer? _queueTimer;
  int _queueLength = 0;

  @override
  void initState() {
    super.initState();
    context.read<TaskBloc>().add(TasksRequested());

    // Start the 30s ping loop + reconnect-drain for the logged-in session.
    _locationService = context.read<LocationService>();
    _locationService.start();

    // Poll the local queue length just for the on-screen badge (demo visibility).
    _queueTimer = Timer.periodic(const Duration(seconds: 2), (_) async {
      final n = await context.read<LocationRepository>().queueLength();
      if (mounted) setState(() => _queueLength = n);
    });
  }

  @override
  void dispose() {
    _locationService.stop();
    _queueTimer?.cancel();
    super.dispose();
  }

  static const _statuses = ['pending', 'in_progress', 'completed', 'cancelled'];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('My Tasks'),
        actions: [
          // Offline-queue badge: watch it grow when you kill the backend, then
          // drain to 0 when it comes back. This is the offline story, visible.
          Center(child: Text('queue: $_queueLength')),
          const SizedBox(width: 12),
          IconButton(
            icon: const Icon(Icons.logout),
            onPressed: () => context.read<AuthBloc>().add(LogoutRequested()),
          ),
        ],
      ),
      body: BlocBuilder<TaskBloc, TaskState>(
        builder: (context, state) {
          switch (state.status) {
            case TaskStatus.loading:
            case TaskStatus.initial:
              return const Center(child: CircularProgressIndicator());
            case TaskStatus.failure:
              return Center(child: Text(state.error ?? 'Error'));
            case TaskStatus.loaded:
              if (state.tasks.isEmpty) {
                return const Center(child: Text('No tasks assigned.'));
              }
              return RefreshIndicator(
                onRefresh: () async => context.read<TaskBloc>().add(TasksRequested()),
                child: ListView.separated(
                  itemCount: state.tasks.length,
                  separatorBuilder: (_, __) => const Divider(height: 1),
                  itemBuilder: (context, i) {
                    final t = state.tasks[i];
                    return ListTile(
                      title: Text(t.title),
                      subtitle: Text(t.description ?? ''),
                      trailing: DropdownButton<String>(
                        value: t.status,
                        items: [
                          for (final s in _statuses)
                            DropdownMenuItem(value: s, child: Text(s)),
                        ],
                        onChanged: (s) {
                          if (s != null) {
                            context.read<TaskBloc>().add(TaskStatusChanged(t.id, s));
                          }
                        },
                      ),
                    );
                  },
                ),
              );
          }
        },
      ),
    );
  }
}
