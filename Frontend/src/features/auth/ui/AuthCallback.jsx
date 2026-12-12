import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { supabase } from "../../../lib/supabase";
import { toast } from "react-toastify";
import LoadingPage from "../../../components/LoadingPage";
import axiosInstance from "../../../config/axiosInstance";

const AuthCallback = () => {
  const navigate = useNavigate();

  useEffect(() => {
    const finishLogin = async () => {
      const {
        data: { session },
        error,
      } = await supabase.auth.getSession();

      if (error || !session) {
        console.error("Login failed");
        navigate("/login");
        return;
      }

      const token = session.access_token;

      try {
        await axiosInstance.get("/api/auth/me/", {
          headers: { Authorization: "Bearer " + token },
        });

        // Token aur uska type dono save karo, taaki axiosInstance
        // sahi prefix (Bearer) use kare Supabase requests ke liye
        localStorage.setItem("token", token);
        localStorage.setItem("tokenType", "Bearer");

        toast.success("User LoggedIn successfully");
        navigate("/dashboard");
      } catch (error) {
        console.error(error);
        navigate("/login");
      }
    };

    finishLogin();
  }, [navigate]);

  return <LoadingPage />;
};

export default AuthCallback;