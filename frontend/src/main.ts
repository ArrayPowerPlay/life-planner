/** App entry: mounts the root Svelte component and registers the service worker. */
import './app.css';
import { mount } from 'svelte';
import App from './App.svelte';
import { registerSW } from './lib/push';

mount(App, { target: document.getElementById('app')! });
registerSW();
