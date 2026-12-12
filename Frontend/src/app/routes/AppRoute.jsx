import React, { useEffect, useMemo, lazy, Suspense } from "react";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import Mainlayout from "../layout/Mainlayout";
const Home = lazy(() => import("../../pages/Home"));
const About = lazy(() => import("../../pages/About"));
const AlexaPlusDemo = lazy(() => import("../../pages/AlexaPlusDemo"));
import AuthLayout from "../layout/AuthLayout";
const Register = lazy(() => import("../../features/auth/ui/Register"));
const Login = lazy(() => import("../../features/auth/ui/Login"));
const AuthCallback = lazy(() => import("../../features/auth/ui/AuthCallback"));
import { useDispatch } from "react-redux";
import { loggedUser } from "../../features/auth/state/authAction";
import PublicLayout from "../layout/PublicLayout";
import LoadingPage from "../../components/LoadingPage";
import ProtectedLayout from "../protected/ProtectedLayout";
import DashboardLayout from "../layout/DashboardLayout";
const Profile = lazy(() => import("../../features/dashboard/ui/components/Profile"));
const ProfileSetup = lazy(() => import("../../components/ProfileSetup/ProfileSetup"));
const EditProfile = lazy(() => import("../../components/ProfileSetup/EditProfile"));
const DashHome = lazy(() => import("../../features/dashboard/ui/pages/DashHome"));
const Feed = lazy(() => import("../../features/posts/ui/page/Feed"));
const CreatePost = lazy(() => import("../../features/posts/ui/components/CreatePost"));
const SearchPage = lazy(() => import("../../features/posts/ui/page/SearchPage"));
const PostDetail = lazy(() => import("../../features/posts/ui/page/PostDetail"));
const GovernmentConsole = lazy(() => import("../../features/government/ui/GovernmentConsole"));
const OrganizationVerification = lazy(() => import("../../features/organizations/ui/OrganizationVerification"));
const OrganizationForms = lazy(() => import("../../features/organizations/ui/OrganizationForms"));
const PublicProfile = lazy(() => import("../../features/dashboard/ui/pages/PublicProfile"));

const AppRoute = () => {
  const dispatch = useDispatch();

  useEffect(() => {
    dispatch(loggedUser());
  }, [dispatch]);

 const router = useMemo(() => createBrowserRouter([
  {
    path: "/auth/callback",
    element: <AuthCallback />,
  },
  {
    path: "/",
    element: <PublicLayout />,
    children: [
      {
        element: <Mainlayout />,
        children: [
          {
            index: true,
            element: <Home />,
          },
          {
            path: "about",
            element: <About />,
          },
          {
            path: "forms",
            element: <OrganizationForms />,
          },
          {
            path: "users/:userId",
            element: <PublicProfile />,
          },
        ],
      },
      {
        path: "alexa-plus",
        element: <AlexaPlusDemo />,
      },
      {
        element: <AuthLayout />,
        children: [
          {
            path: "login",
            element: <Login />,
          },
          {
            path: "register",
            element: <Register />,
          },
        ],
      },
    ],
  },
  {
    path: "/dashboard",
    element: <ProtectedLayout />,
    children: [
      {
        element: <DashboardLayout />,
        children: [
          {
            index: true,
            element: <Feed />,
          },
          {
            path: "create",
            element: <CreatePost />,
          },
          {
            path: "profile",
            element: <Profile />,
          },
          {
            path: "profile-setup",
            element: <ProfileSetup />,
          },
          {
            path: "edit-profile",
            element: <EditProfile />,
          },
          {
            path: "search",
            element: <SearchPage/>,
          },
          {
            path: "posts/:postId",
            element: <PostDetail />,
          },
          {
            path:"profilesetup",
            element:<ProfileSetup />
          },
          {
            path: "government",
            element: <GovernmentConsole />,
          },
          {
            path: "organization-verification",
            element: <OrganizationVerification />,
          },
          {
            path: "organization-forms",
            element: <OrganizationForms />,
          },
          {
            path: "users/:userId",
            element: <PublicProfile />,
          }
        ],
      },
    ],
  },
 ]), []);

  return <Suspense fallback={<LoadingPage />}><RouterProvider router={router} /></Suspense>;
  
};

export default AppRoute;