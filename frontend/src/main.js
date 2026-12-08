import { createApp } from 'vue';
import App from './App.vue';
import router from './router';
import 'bootstrap/dist/css/bootstrap-grid.min.css';
import './style.css';
import './productLanding.css';
import './workspace.css';

const app = createApp(App);
app.use(router);
if (document.getElementById('shop-product-data')) router.isReady().then(() => app.mount('#app'));
else app.mount('#app');
