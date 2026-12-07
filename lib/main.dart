import 'package:flutter/material.dart';

void main() => runApp(const ExampleApp());

/// A deliberately tiny app. It exists so the release pipeline in this repo
/// has something real to build, sign and upload. Replace it with your app.
class ExampleApp extends StatelessWidget {
  const ExampleApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Example App',
      theme: ThemeData(colorSchemeSeed: Colors.indigo),
      home: const CounterPage(),
    );
  }
}

class CounterPage extends StatefulWidget {
  const CounterPage({super.key});

  @override
  State<CounterPage> createState() => _CounterPageState();
}

class _CounterPageState extends State<CounterPage> {
  int _count = 0;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Example App')),
      body: Center(
        child: Text(
          'Released $_count times',
          key: const Key('counter'),
          style: Theme.of(context).textTheme.headlineSmall,
        ),
      ),
      floatingActionButton: FloatingActionButton(
        tooltip: 'Ship it',
        onPressed: () => setState(() => _count++),
        child: const Icon(Icons.rocket_launch),
      ),
    );
  }
}
