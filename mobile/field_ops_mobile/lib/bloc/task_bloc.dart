// TaskBloc — loads the agent's tasks and applies status changes.
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:equatable/equatable.dart';

import '../data/task_repository.dart';
import '../models/task.dart';

// ── Events ──
sealed class TaskEvent extends Equatable {
  const TaskEvent();
  @override
  List<Object?> get props => [];
}

class TasksRequested extends TaskEvent {}

class TaskStatusChanged extends TaskEvent {
  const TaskStatusChanged(this.taskId, this.status);
  final int taskId;
  final String status;
  @override
  List<Object?> get props => [taskId, status];
}

// ── States ──
enum TaskStatus { initial, loading, loaded, failure }

class TaskState extends Equatable {
  const TaskState({this.status = TaskStatus.initial, this.tasks = const [], this.error});
  final TaskStatus status;
  final List<Task> tasks;
  final String? error;

  TaskState copyWith({TaskStatus? status, List<Task>? tasks, String? error}) =>
      TaskState(
        status: status ?? this.status,
        tasks: tasks ?? this.tasks,
        error: error,
      );

  @override
  List<Object?> get props => [status, tasks, error];
}

// ── Bloc ──
class TaskBloc extends Bloc<TaskEvent, TaskState> {
  TaskBloc(this._repo) : super(const TaskState()) {
    on<TasksRequested>(_onRequested);
    on<TaskStatusChanged>(_onStatusChanged);
  }

  final TaskRepository _repo;

  Future<void> _onRequested(TasksRequested e, Emitter<TaskState> emit) async {
    emit(state.copyWith(status: TaskStatus.loading));
    try {
      final tasks = await _repo.fetchTasks();
      emit(state.copyWith(status: TaskStatus.loaded, tasks: tasks));
    } catch (_) {
      emit(state.copyWith(status: TaskStatus.failure, error: 'Failed to load tasks'));
    }
  }

  Future<void> _onStatusChanged(TaskStatusChanged e, Emitter<TaskState> emit) async {
    try {
      final updated = await _repo.updateStatus(e.taskId, e.status);
      // Replace the changed task in-place so the list rebuilds with the new status.
      final tasks = state.tasks
          .map((t) => t.id == updated.id ? updated : t)
          .toList();
      emit(state.copyWith(status: TaskStatus.loaded, tasks: tasks));
    } catch (_) {
      emit(state.copyWith(error: 'Could not update task'));
    }
  }
}
