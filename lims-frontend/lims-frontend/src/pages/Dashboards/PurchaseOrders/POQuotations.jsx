import React, { useState, useEffect } from 'react';
import { Button, message, Tag, Badge, Table, Card, Tooltip, Space } from 'antd';
import { 
  ReloadOutlined, 
  EyeOutlined,
  CalendarOutlined,
  ShoppingOutlined
} from '@ant-design/icons';
import axios from 'axios';
import PODetailsModal from './components/PODetailsModal';

const POQuotations = ({ refreshTrigger }) => {
  const [loading, setLoading] = useState(false);
  const [purchaseOrders, setPurchaseOrders] = useState([]);
  const [viewModalVisible, setViewModalVisible] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);
  

  useEffect(() => {
    fetchPurchaseOrders();
  }, [refreshTrigger]);

  const fetchPurchaseOrders = async () => {
    try {
      setLoading(true);
      const response = await axios.get('http://localhost:8000/api/purchase-orders/supervisor/po-list');
      const pos = response.data.purchase_orders || [];
      setPurchaseOrders(pos);
    } catch (error) {
      console.error('Error fetching purchase orders:', error);
      message.error('Failed to fetch purchase orders');
    } finally {
      setLoading(false);
    }
  };



  const handleViewPO = (po) => {
    setSelectedPO(po);
    setViewModalVisible(true);
  };



  if (loading && purchaseOrders.length === 0) {
    return (
      <div style={{ 
        textAlign: 'center', 
        padding: 80,
        background: '#f5f7fa',
        borderRadius: 16,
        margin: 24
      }}>
        <div className="spinner"></div>
        <p style={{ marginTop: 24, fontSize: 16, color: '#666' }}>Loading purchase orders...</p>
      </div>
    );
  }

  if (purchaseOrders.length === 0) {
    return (
      <div style={{ 
        textAlign: 'center', 
        padding: 80, 
        background: '#f5f7fa',
        borderRadius: 16,
        margin: 24
      }}>
        <ShoppingOutlined style={{ fontSize: 64, color: '#bfbfbf', marginBottom: 24 }} />
        <h3 style={{ color: '#595959', marginBottom: 8 }}>No Purchase Orders Yet</h3>
        <p style={{ color: '#8c8c8c' }}>Create a new PO from the Generate PO tab to get started</p>
      </div>
    );
  }

  return (
    <div style={{ padding: '0 8px' }}>
      {/* Purchase Orders Table Card */}
      <Card
        bordered={false}
        style={{
          borderRadius: 12,
          boxShadow: '0 2px 8px rgba(0,0,0,0.08)'
        }}
        bodyStyle={{ padding: 0 }}
      >
        <div style={{ 
          padding: '20px 24px',
          background: '#fafafa',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex', 
          justifyContent: 'space-between', 
          alignItems: 'center' 
        }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 18, fontWeight: 600, color: '#262626' }}>
              <ShoppingOutlined style={{ marginRight: 8, color: '#1890ff' }} />
              Purchase Orders
            </h3>
            <p style={{ margin: '4px 0 0', color: '#8c8c8c', fontSize: 13 }}>
              View all purchase orders
            </p>
          </div>
          <Space>
            <Tag style={{ fontSize: 13, padding: '4px 12px', background: '#e6f7ff', color: '#1890ff', border: '1px solid #91d5ff' }}>
              {purchaseOrders.length} Orders
            </Tag>
            <Button 
              icon={<ReloadOutlined />} 
              onClick={fetchPurchaseOrders} 
              loading={loading}
              style={{ borderRadius: 6 }}
            >
              Refresh
            </Button>
          </Space>
        </div>

        <div style={{ padding: '16px 24px' }}>
          <Table
            dataSource={purchaseOrders}
            rowKey="id"
            loading={loading}
            pagination={{
              pageSize: 10,
              showSizeChanger: true,
              showTotal: (total, range) => (
                <span style={{ color: '#666' }}>
                  {range[0]}-{range[1]} of {total}
                </span>
              ),
              pageSizeOptions: ['10', '20', '50']
            }}
            scroll={{ x: 1200 }}
          >
            <Table.Column
              title="Sl No."
              key="index"
              width={80}
              align="center"
              render={(_, __, index) => (
                <span style={{ fontWeight: 500, color: '#595959' }}>
                  {index + 1}
                </span>
              )}
            />

            <Table.Column
              title="PO Number"
              dataIndex="po_number"
              key="po_number"
              align="center"
              width={140}
              render={(text, record) => (
                <div>
                  <div style={{ 
                    display: 'flex', 
                    alignItems: 'center', 
                    gap: 6,
                    marginBottom: 4
                  }}>
                    <span style={{ 
                      fontSize: 14,
                      alignItems: 'center',  
                      fontWeight: 600,
                      color: '#1890ff'
                    }}>
                      {text}
                    </span>
                    {record.status === 'In Progress' && (
                      <Badge status="processing" />
                    )}
                    {record.status === 'Completed' && (
                      <Badge status="success" />
                    )}
                  </div>
                  <div style={{ 
                    fontSize: 11, 
                    color: '#8c8c8c',
                    display: 'flex',
                    alignItems: 'center',
                    gap: 4
                  }}>
                    <CalendarOutlined />
                    {new Date(record.created_at).toLocaleDateString('en-IN', {
                      day: '2-digit',
                      month: 'short',
                      year: 'numeric'
                    })}
                  </div>
                </div>
              )}
            />

            <Table.Column
              title="Product Name"
              dataIndex="product_name"
              key="product_name"
              align="center"
              width={180}
              render={(text) => (
                <span style={{ color: text ? '#434343' : '#bfbfbf', fontSize: 13 }}>
                  {text || '—'}
                </span>
              )}
            />

            <Table.Column
              title="Customer Details"
              dataIndex="customer_details"
              key="customer_details"
              align="center"
              width={200}
              ellipsis={true}
              render={(text) => (
                <Tooltip title={text}>
                  <div style={{ 
                    color: '#434343',
                    fontSize: 13
                  }}>
                    {text?.substring(0, 40)}{text?.length > 40 ? '...' : ''}
                  </div>
                </Tooltip>
              )}
            />

              {/* PO Status Column
              <Table.Column
                title="PO Status"
                dataIndex="workflow_stage"
                key="workflow_stage"
                width={180}
                align="center"
                render={(stage) => {
                  const stageConfig = {
                    'supervisor_created': { 
                      text: 'Pending', 
                      icon: <ClockCircleOutlined />,
                      background: '#fffbe6',
                      color: '#faad14',
                      borderColor: '#ffe58f'
                    },
                    'scientist_assigned': { 
                      text: 'With Scientist', 
                      icon: <ExperimentOutlined />,
                      background: '#e6f7ff',
                      color: '#1890ff',
                      borderColor: '#91d5ff'
                    },
                    'operator_assigned': { 
                      text: 'With Operators', 
                      icon: <TeamOutlined />,
                      background: '#e6fffb',
                      color: '#13c2c2',
                      borderColor: '#87e8de'
                    },
                    'completed': { 
                      text: 'Completed', 
                      icon: <CheckCircleOutlined />,
                      background: '#f6ffed',
                      color: '#52c41a',
                      borderColor: '#b7eb8f'
                    }
                  };
                  
                  const config = stageConfig[stage] || stageConfig['supervisor_created'];
                  
                  return (
                    <Tooltip title={`PO Status: ${config.text}`}>
                      <Tag
                        icon={config.icon}
                        style={{ 
                          fontSize: 12,
                          padding: '4px 12px',
                          fontWeight: 500,
                          background: config.background,
                          color: config.color,
                          border: `1px solid ${config.borderColor}`,
                          borderRadius: 6
                        }}
                      >
                        {config.text}
                      </Tag>
                    </Tooltip>
                  );
                }}
              /> */}

            {/* Workflow Stage Column - Light background style */}
            {/* <Table.Column
              title="Workflow Stage"
              dataIndex="status"
              key="status"
              width={130}
              align="center"
              render={(status) => {
                const statusConfig = {
                  'Pending': {
                    icon: <ClockCircleOutlined />,
                    background: '#fffbe6',
                    color: '#faad14',
                    borderColor: '#ffe58f'
                  },
                  'In Progress': {
                    icon: <SyncOutlined spin />,
                    background: '#e6f7ff',
                    color: '#1890ff',
                    borderColor: '#91d5ff'
                  },
                  'Completed': {
                    icon: <CheckCircleOutlined />,
                    background: '#f6ffed',
                    color: '#52c41a',
                    borderColor: '#b7eb8f'
                  }
                };

                const config = statusConfig[status] || statusConfig['Pending'];

                return (
                  <Tag
                    icon={config.icon}
                    style={{ 
                      fontSize: 12,
                      padding: '4px 12px',
                      fontWeight: 500,
                      background: config.background,
                      color: config.color,
                      border: `1px solid ${config.borderColor}`,
                      borderRadius: 6
                    }}
                  >
                    {status}
                  </Tag>
                );
              }}
            /> */}

            <Table.Column
              title="Actions"
              key="action"
              width={150}
              align="center"
              render={(_, record) => (
                <Tooltip title="View Details">
                  <Button
                    type="default"
                    size="small"
                    icon={<EyeOutlined />}
                    onClick={() => handleViewPO(record)}
                    style={{ borderRadius: 4, fontSize: 12 }}
                  >
                    Details
                  </Button>
                </Tooltip>
              )}
            />
          </Table>
        </div>
      </Card>

      {/* PO Details Modal */}
      <PODetailsModal
        visible={viewModalVisible}
        onClose={() => setViewModalVisible(false)}
        selectedPO={selectedPO}
      />

      <style>{`
        .ant-table-thead > tr > th {
          background: #fafafa !important;
          font-weight: 600 !important;
          color: #262626 !important;
          font-size: 13px !important;
          border-bottom: 2px solid #f0f0f0 !important;
        }
        .ant-table-tbody > tr:hover > td {
          background: #e6f7ff !important;
        }
        .ant-table-tbody > tr > td {
          border-bottom: 1px solid #f0f0f0 !important;
        }
        .spinner {
          border: 4px solid #f3f3f3;
          border-top: 4px solid #1890ff;
          border-radius: 50%;
          width: 40px;
          height: 40px;
          animation: spin 1s linear infinite;
          margin: 0 auto;
        }
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
};

export default POQuotations;