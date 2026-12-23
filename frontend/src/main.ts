// SPDX-License-Identifier: GPL-3.0-or-later
import '@fontsource-variable/inter';
import '@fontsource-variable/jetbrains-mono';
import './styles/tema.css';

import { mount } from 'svelte';

import App from './App.svelte';

export default mount(App, { target: document.getElementById('app')! });
