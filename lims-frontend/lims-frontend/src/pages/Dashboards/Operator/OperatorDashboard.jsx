import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Layout, Menu, Typography, Button, Drawer } from 'antd';
import { 
  FileAddOutlined,
  FileSearchOutlined,
  LogoutOutlined,
  MenuOutlined
} from '@ant-design/icons';
import cmtiLogo from '../../../assets/cmti.webp';
import OperatorPOList from './OperatorPOList';
import OperatorActivitySelect from './OperatorActivitySelect';

const { Content, Sider } = Layout;
const { Text } = Typography;

const OperatorDashboard = () => {
  const [selectedMenu, setSelectedMenu] = useState('view-reports');
  const [collapsed, setCollapsed] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  
  // Get user from localStorage
  const user = JSON.parse(localStorage.getItem("user") || '{"name":"Operator","employee_id":"OP001"}');

  // Check if mobile
  const [isMobile, setIsMobile] = React.useState(window.innerWidth < 768);
  
  React.useEffect(() => {  
    const handleResize = () => {
      setIsMobile(window.innerWidth < 768);
    };
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);


  const navigate = useNavigate();

  const handleLogout = () => {
    localStorage.removeItem("user");
    navigate('/');
  };

  const handlePOSelected = (po) => {
    setSelectedPO(po);
    setSelectedMenu('add-report');
  };

  const handleBackToPOList = () => {
    setSelectedPO(null);
    setSelectedMenu('view-reports');
  };

  const menuItems = [
    {
      key: 'add-report',
      icon: <FileAddOutlined />,
      label: 'Add Report'
    },
    {
      key: 'view-reports',
      icon: <FileSearchOutlined />,
      label: 'View Reports'
    }
  ];

  const handleMenuClick = ({ key }) => {
    setSelectedMenu(key);
    if (isMobile) setMobileDrawerOpen(false);
  };

  const renderContent = () => {
    if (selectedMenu === 'add-report' && selectedPO) {
      return <OperatorActivitySelect selectedPO={selectedPO} onBack={handleBackToPOList} />;
    } else if (selectedMenu === 'add-report') {
      return <OperatorActivitySelect selectedPO={null} />;
    } else if (selectedMenu === 'view-reports') {
      return <OperatorPOList operator={user} onPOSelected={handlePOSelected} />;
    }
  };

  return (
    <Layout style={{ minHeight: "100vh", width: "100vw" }}>
      {/* Sidebar */}
      <Sider
        width={200}
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        style={{
          background: "#fff",
          borderRight: "1px solid #e8e8e8",
          height: "100vh",
          position: "fixed",
          left: 0,
          top: 0,
          bottom: 0,
          overflow: "auto",
          zIndex: 1000
        }}
        breakpoint="lg"
        collapsedWidth="80"
      >
        {/* Logo Section */}
        <div style={{ 
          padding: collapsed ? "16px 8px" : "24px 16px",
          borderBottom: "1px solid #e8e8e8",
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          background: "#fff"
        }}>
          <img 
            src={cmtiLogo} 
            alt="CMTI Logo" 
            style={{ 
              width: collapsed ? "40px" : "80px",
              height: "auto",
              objectFit: "contain"
            }} 
          />
        </div>

        {/* Menu Items */}
        <Menu
          mode="inline"
          selectedKeys={[selectedMenu]}
          style={{ 
            borderRight: 0, 
            marginTop: "20px",
            background: "transparent"
          }}
          items={menuItems}
          onClick={handleMenuClick}
        />

        {/* Logout Button */}
        <div style={{
          position: "absolute",
          bottom: "60px",
          left: 0,
          right: 0,
          padding: collapsed ? "12px 8px" : "12px 16px"
        }}>
          <Button
            danger
            icon={<LogoutOutlined />}
            onClick={handleLogout}
            block={!collapsed}
            style={{
              width: collapsed ? "auto" : "100%",
              margin: collapsed ? "0 auto" : 0,
              display: "flex",
              justifyContent: "center",
              alignItems: "center"
            }}
          >
            {!collapsed && "Logout"}
          </Button>
        </div>

        {/* Copyright Footer */}
        <div style={{ 
          position: "absolute",
          bottom: "16px",
          left: 0,
          right: 0,
          padding: collapsed ? "8px" : "0 16px",
          textAlign: "center",
          fontSize: "11px",
          color: "#999"
        }}>
          {!collapsed && "© 2025 cmti. All rights reserved."}
        </div>
      </Sider>

      {/* Main Content Area */}
      <Layout style={{ 
        marginLeft: collapsed ? 80 : 200,
        minHeight: "100vh",
        transition: "margin-left 0.2s"
      }}>
        <Content style={{
          background: "#f5f5f5",
          minHeight: "100vh",
          width: "100%"
        }}>
          {renderContent()}
        </Content>
      </Layout>
    </Layout>
  );
};

export default OperatorDashboard;