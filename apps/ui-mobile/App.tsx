import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { parentModule } from './src/parent/ParentModule';
import ParentExpoApp from './src/parent/presentation/ParentExpoApp';

/** Application composition root: wire adapters into the presentation shell once. */
export default function App(): React.JSX.Element {
  return <SafeAreaProvider><ParentExpoApp application={parentModule} /></SafeAreaProvider>;
}
