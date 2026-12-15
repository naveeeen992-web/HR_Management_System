import 'package:flutter/widgets.dart';

sealed class AsyncValue<T> {
  const AsyncValue();

  const factory AsyncValue.data(T value) = AsyncData<T>;
  const factory AsyncValue.loading() = AsyncLoading<T>;
  const factory AsyncValue.error(Object error, StackTrace stackTrace) = AsyncError<T>;

  T? get valueOrNull => switch (this) {
    AsyncData<T>(:final value) => value,
    _ => null,
  };

  R when<R>({
    required R Function(T data) data,
    required R Function(Object error, StackTrace stackTrace) error,
    required R Function() loading,
  }) {
    return switch (this) {
      AsyncData<T>(:final value) => data(value),
      AsyncLoading<T>() => loading(),
      AsyncError<T>(error: final e, stackTrace: final st) => error(e, st),
    };
  }
}

class AsyncData<T> extends AsyncValue<T> {
  const AsyncData(this.value);
  final T value;
}

class AsyncLoading<T> extends AsyncValue<T> {
  const AsyncLoading();
}

class AsyncError<T> extends AsyncValue<T> {
  const AsyncError(this.error, this.stackTrace);
  final Object error;
  final StackTrace stackTrace;
}

abstract class ProviderListenable<T> {
  const ProviderListenable();
}

abstract class ProviderBase<T> extends ProviderListenable<T> {
  const ProviderBase();
}

class _ProviderSlot {
  _ProviderSlot([this.value]);
  dynamic value;
  final Set<VoidCallback> listeners = <VoidCallback>{};
  final List<VoidCallback> disposeCallbacks = <VoidCallback>[];
  Object? owner;

  void notify() {
    for (final cb in List<VoidCallback>.from(listeners)) {
      cb();
    }
  }

  void dispose() {
    for (final cb in disposeCallbacks) {
      cb();
    }
    disposeCallbacks.clear();
    listeners.clear();
  }
}

class ProviderContainer {
  ProviderContainer({this.overrides = const []});

  final List<Override> overrides;
  final Map<ProviderBase<dynamic>, _ProviderSlot> _slots = {};

  _ProviderSlot _ensureSlot(ProviderBase<dynamic> provider) {
    final existing = _slots[provider];
    if (existing != null) return existing;

    final override = overrides.where((o) => o.target == provider).firstOrNull;
    if (override != null) {
      final slot = _ProviderSlot(override.create(this));
      _slots[provider] = slot;
      return slot;
    }

    if (provider is _DynamicCreatableProvider) {
      final slot = _ProviderSlot();
      _slots[provider] = slot;
      final watched = <ProviderBase<dynamic>>{};
      final ref = _RefImpl(
        this,
        slot,
        onWatch: (dep) {
          if (watched.add(dep)) {
            listen(dep, () {
              slot.value = provider.createDynamic(_RefImpl(this, slot, onWatch: null));
              slot.notify();
            });
          }
        },
      );
      slot.value = provider.createDynamic(ref);
      return slot;
    }

    if (provider is NotifierProvider<dynamic, dynamic>) {
      final notifier = provider.create();
      final slot = _ProviderSlot();
      slot.owner = notifier;
      _slots[provider] = slot;
      final ref = _RefImpl(this, slot, onWatch: null);
      notifier._ref = ref;
      notifier._slot = slot;
      slot.value = notifier.build();
      return slot;
    }

    throw UnsupportedError('Unsupported provider $provider');
  }

  T read<T>(ProviderListenable<T> listenable) {
    if (listenable is _NotifierAccessor) {
      final target = (listenable as _NotifierAccessor<dynamic, dynamic>).provider;
      final slot = _ensureSlot(target);
      return slot.owner as T;
    }
    if (listenable is ProviderBase<T>) {
      return _ensureSlot(listenable).value as T;
    }
    throw UnsupportedError('Unsupported listenable $listenable');
  }

  void Function() listen<T>(ProviderBase<T> provider, void Function() listener) {
    final slot = _ensureSlot(provider);
    slot.listeners.add(listener);
    return () => slot.listeners.remove(listener);
  }

  void dispose() {
    for (final slot in _slots.values) {
      slot.dispose();
    }
    _slots.clear();
  }
}

class Override {
  const Override(this.target, this.create);
  final ProviderBase<dynamic> target;
  final Object? Function(ProviderContainer container) create;
}

abstract class Ref {
  T read<T>(ProviderListenable<T> provider);
  T watch<T>(ProviderBase<T> provider);
  void onDispose(VoidCallback cb);
}

class _RefImpl implements Ref {
  _RefImpl(this.container, this.slot, {this.onWatch});
  final ProviderContainer container;
  final _ProviderSlot slot;
  final void Function(ProviderBase<dynamic> dep)? onWatch;

  @override
  T read<T>(ProviderListenable<T> provider) => container.read(provider);

  @override
  T watch<T>(ProviderBase<T> provider) {
    onWatch?.call(provider);
    return container.read(provider);
  }

  @override
  void onDispose(VoidCallback cb) {
    slot.disposeCallbacks.add(cb);
  }
}

abstract class _DynamicCreatableProvider<T> extends ProviderBase<T> {
  const _DynamicCreatableProvider();
  dynamic createDynamic(Ref ref);
}

class Provider<T> extends _DynamicCreatableProvider<T> {
  const Provider(this.create);
  final T Function(Ref ref) create;

  @override
  dynamic createDynamic(Ref ref) => create(ref);

  Override overrideWithValue(T value) => Override(this, (_) => value);
  Override overrideWith(T Function(Ref ref) fn) =>
      Override(this, (c) => fn(_RefImpl(c, _ProviderSlot())));
}

class _NotifierAccessor<N, S> extends ProviderListenable<N> {
  const _NotifierAccessor(this.provider);
  final NotifierProvider<dynamic, S> provider;
}

abstract class Notifier<TState> {
  late Ref _ref;
  late _ProviderSlot _slot;

  Ref get ref => _ref;

  TState get state => _slot.value as TState;
  set state(TState next) {
    _slot.value = next;
    _slot.notify();
  }

  TState build();
}

class NotifierProvider<N extends Notifier<TState>, TState> extends ProviderBase<TState> {
  const NotifierProvider(this.create);
  final N Function() create;

  ProviderListenable<N> get notifier => _NotifierAccessor<N, TState>(this);
}

abstract class WidgetRef {
  T read<T>(ProviderListenable<T> provider);
  T watch<T>(ProviderBase<T> provider);
}

class ProviderScope extends StatefulWidget {
  const ProviderScope({
    super.key,
    this.overrides = const [],
    required this.child,
  });

  final List<Override> overrides;
  final Widget child;

  static ProviderContainer containerOf(BuildContext context) {
    final scope = context.dependOnInheritedWidgetOfExactType<_InheritedProviderScope>();
    if (scope == null) {
      throw FlutterError('No ProviderScope found in widget tree');
    }
    return scope.container;
  }

  @override
  State<ProviderScope> createState() => _ProviderScopeState();
}

class _ProviderScopeState extends State<ProviderScope> {
  late final ProviderContainer _container = ProviderContainer(overrides: widget.overrides);

  @override
  void dispose() {
    _container.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return _InheritedProviderScope(container: _container, child: widget.child);
  }
}

class _InheritedProviderScope extends InheritedWidget {
  const _InheritedProviderScope({required this.container, required super.child});
  final ProviderContainer container;

  @override
  bool updateShouldNotify(_InheritedProviderScope oldWidget) => container != oldWidget.container;
}

abstract class ConsumerStatefulWidget extends StatefulWidget {
  const ConsumerStatefulWidget({super.key});

  @override
  ConsumerState<ConsumerStatefulWidget> createState();
}

abstract class ConsumerState<T extends ConsumerStatefulWidget> extends State<T> implements WidgetRef {
  final Map<ProviderBase<dynamic>, VoidCallback> _subscriptions = {};
  ProviderContainer? _container;

  WidgetRef get ref => this;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _container = ProviderScope.containerOf(context);
  }

  @override
  TResult read<TResult>(ProviderListenable<TResult> provider) {
    final c = _container ?? ProviderScope.containerOf(context);
    return c.read(provider);
  }

  @override
  TResult watch<TResult>(ProviderBase<TResult> provider) {
    final c = _container ?? ProviderScope.containerOf(context);
    _subscriptions.putIfAbsent(provider, () {
      return c.listen(provider, () {
        if (mounted) setState(() {});
      });
    });
    return c.read(provider);
  }

  @override
  void dispose() {
    for (final unsub in _subscriptions.values) {
      unsub();
    }
    _subscriptions.clear();
    super.dispose();
  }
}

abstract class ConsumerWidget extends ConsumerStatefulWidget {
  const ConsumerWidget({super.key});

  Widget build(BuildContext context, WidgetRef ref);

  @override
  ConsumerState<ConsumerWidget> createState() => _ConsumerWidgetState();
}

class _ConsumerWidgetState extends ConsumerState<ConsumerWidget> {
  @override
  Widget build(BuildContext context) => widget.build(context, this);
}
