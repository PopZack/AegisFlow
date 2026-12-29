import { createRouter, createWebHistory } from 'vue-router'
import Approvals from './views/Approvals.vue'
import TaskDetail from './views/TaskDetail.vue'
import Workbench from './views/Workbench.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Workbench },
    { path: '/tasks/:id', component: TaskDetail },
    { path: '/approvals', component: Approvals },
  ],
})
