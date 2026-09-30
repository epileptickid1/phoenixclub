import { createRouter, createWebHistory } from 'vue-router';
import HomeView from './views/HomeView.vue';
import CategoryView from './views/CategoryView.vue';
import ProductDetailView from './views/ProductDetailView.vue';
import AdminView from './views/AdminView.vue';
import AdminLoginView from './views/AdminLoginView.vue';

const routes = [
  { path: '/', name: 'home', component: HomeView },
  { path: '/category/:slug', name: 'category', component: CategoryView, props: true },
  { path: '/product/:id', name: 'product-detail', component: ProductDetailView, props: true },
  { path: '/admin/login', name: 'admin-login', component: AdminLoginView },
  { 
    path: '/admin', 
    name: 'admin', 
    component: AdminView,
    meta: { requiresAdmin: true }
  }
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to, from, next) => {
  const isAdmin = localStorage.getItem('admin_token') === 'phoenix_admin_secret_2026';
  if (to.meta.requiresAdmin && !isAdmin) {
    next('/admin/login');
  } else {
    next();
  }
});

export default router;