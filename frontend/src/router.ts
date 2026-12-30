import { createRouter, createWebHistory } from 'vue-router'
import Approvals from './views/Approvals.vue'
import TaskDetail from './views/TaskDetail.vue'
import TaskList from './views/TaskList.vue'
import Workbench from './views/Workbench.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Workbench },
    { path: '/tasks', component: TaskList },
    { path: '/tasks/:id', component: TaskDetail },
    { path: '/approvals', component: Approvals },
  ],
})
