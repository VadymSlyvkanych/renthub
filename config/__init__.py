import pymysql

# PyMySQL acts as a drop-in replacement for mysqlclient (no native build deps).
pymysql.install_as_MySQLdb()
